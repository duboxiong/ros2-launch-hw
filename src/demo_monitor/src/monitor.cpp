// 任务书 3：monitor
//   - 启动时打印一条醒目的启动日志（含 pid）；
//   - 订阅指定 topic，把收到的每条消息追加写入文件（默认 monitor_log.txt）；
//   - 能被 SIGINT 关闭：打印 "[monitor] shutting down gracefully" 后**主动退出**（退出码 0）；
//   - 按【老师补充说明】实现"自行退出"，本实现选的是条件（1）：启动后运行满 lifetime_sec（默认 15）秒自动退出。
//
// 为什么选条件（1）15 秒、而不是条件（2）"收满 5 条消息"：
//   补充说明第 3 条已明确：chain 里 monitor 是在 talker 退出之后才启动的，此时 topic 上没有发布者，
//   monitor 一条消息都收不到。若按"收满 5 条"退出，chain 里的 monitor 会永远不退出，
//   OnProcessExit(monitor) 也就永不触发，整条事件链会挂住。所以只能用"运行满 15 秒"这条。
//   写文件功能改在 monitor_demo.launch.py（talker + monitor 同时跑）里验证，见 README §7。
//
// 关于 SIGINT：rclcpp::init() 默认会装自己的 SIGINT/SIGTERM 处理函数（收到就 shutdown，来不及打日志）。
//   这里在 init() 之后用 sigaction() 覆盖成"只置标志位"，由主循环收尾：先打印关闭日志、关文件，
//   再调用 rclcpp::shutdown() 并 return 0。这样既满足"打印关闭日志"，也满足"要真的退出"。

#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <exception>
#include <fstream>
#include <iomanip>
#include <memory>
#include <mutex>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

namespace
{
volatile std::sig_atomic_t g_shutdown_requested = 0;
}  // namespace

// 信号处理函数里只做"置位"这一件事：日志、文件 IO、加锁都不是异步信号安全的，
// 放到主循环里做才安全。
static void handle_shutdown_signal(int signal_number)
{
  (void)signal_number;
  g_shutdown_requested = 1;
}

class Monitor : public rclcpp::Node
{
public:
  Monitor()
  : Node("monitor")
  {
    topic_ = this->declare_parameter<std::string>("topic", "chatter");
    log_file_ = this->declare_parameter<std::string>("log_file", "monitor_log.txt");

    // lifetime_sec 应该传小数（"15.0"）。如果有人传了 "15"（整数），rclcpp 的 double 参数
    // 会因类型不匹配抛 InvalidParameterTypeException，这里兜底成默认值并告警，
    // 避免节点直接起不来。
    try {
      lifetime_sec_ = this->declare_parameter<double>("lifetime_sec", 15.0);
    } catch (const std::exception & exc) {
      lifetime_sec_ = 15.0;
      RCLCPP_WARN(this->get_logger(),
        "[monitor] 参数 lifetime_sec 类型不对（%s），已回退到 15.0 秒；请写成 15.0 这种小数",
        exc.what());
    }

    // 与 talker 的 publisher 用同一套 QoS：KeepLast(10) + TRANSIENT_LOCAL。
    // 主要给 monitor_demo.launch.py 用：monitor 比 talker 晚一点点启动时也能补收到历史样本。
    rclcpp::QoS qos(rclcpp::KeepLast(10));
    qos.transient_local().reliable();

    subscription_ = this->create_subscription<std_msgs::msg::String>(
      topic_, qos,
      [this](const std_msgs::msg::String & msg) {this->on_message(msg);});

    log_stream_.open(log_file_, std::ios::out | std::ios::app);
    if (!log_stream_.is_open()) {
      RCLCPP_ERROR(this->get_logger(), "[monitor] 无法打开日志文件 '%s'", log_file_.c_str());
    }

    char lifetime_text[32] = {0};
    std::snprintf(lifetime_text, sizeof(lifetime_text), "%.1f", lifetime_sec_);
    RCLCPP_WARN(this->get_logger(),
      "==================== [monitor] started, pid=%d, topic='%s', log_file='%s', "
      "自退出条件: 运行满 %s 秒 ====================",
      static_cast<int>(::getpid()), topic_.c_str(), log_file_.c_str(), lifetime_text);
  }

  double lifetime_sec() const {return lifetime_sec_;}

  // 退出前统一收尾：打印关闭日志（含退出原因）、关闭文件。
  // SIGINT 和"运行满 15 秒"两种情况都走这里，保证日志格式一致、且都真的退出。
  void shutdown_gracefully(const std::string & reason)
  {
    RCLCPP_WARN(this->get_logger(),
      "==================== [monitor] shutting down gracefully, reason=%s, "
      "共收到 %zu 条消息，日志文件 '%s' ====================",
      reason.c_str(), message_count_, log_file_.c_str());

    std::lock_guard<std::mutex> lock(file_mutex_);
    if (log_stream_.is_open()) {
      log_stream_.flush();
      log_stream_.close();
    }
  }

private:
  void on_message(const std_msgs::msg::String & msg)
  {
    ++message_count_;
    RCLCPP_INFO(this->get_logger(),
      "[monitor] 收到第 %zu 条消息: '%s'", message_count_, msg.data.c_str());

    std::lock_guard<std::mutex> lock(file_mutex_);
    if (log_stream_.is_open()) {
      const double stamp_s = static_cast<double>(this->now().nanoseconds()) / 1e9;
      log_stream_ << '[' << std::fixed << std::setprecision(3) << stamp_s << "] ["
                  << message_count_ << "] " << msg.data << std::endl;   // endl 立即 flush
    }
  }

  std::string topic_;
  std::string log_file_;
  double lifetime_sec_{15.0};
  size_t message_count_{0};
  std::mutex file_mutex_;
  std::ofstream log_stream_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  // 覆盖 rclcpp 默认的 SIGINT/SIGTERM 处理函数（见文件头说明）
  struct sigaction action = {};
  action.sa_handler = handle_shutdown_signal;
  sigemptyset(&action.sa_mask);
  action.sa_flags = 0;
  sigaction(SIGINT, &action, nullptr);
  sigaction(SIGTERM, &action, nullptr);

  auto node = std::make_shared<Monitor>();

  const double lifetime = std::max(node->lifetime_sec(), 0.1);
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::duration<double>(lifetime);

  std::string reason;
  while (rclcpp::ok()) {
    if (0 != g_shutdown_requested) {
      reason = "收到 SIGINT/SIGTERM（终端 Ctrl+C 或 launch 发出的信号）";
      break;
    }
    if (std::chrono::steady_clock::now() >= deadline) {
      char text[64] = {0};
      std::snprintf(text, sizeof(text), "运行满 %.1f 秒，触发自退出条件（1）", lifetime);
      reason = text;
      break;
    }
    rclcpp::spin_some(node);
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
  }

  if (reason.empty()) {
    reason = "rclcpp context 已关闭";
  }

  node->shutdown_gracefully(reason);
  node.reset();          // 先析构节点（发布/订阅/参数），再关 context
  rclcpp::shutdown();    // 主动调用 shutdown，然后 return 0
  return 0;
}
