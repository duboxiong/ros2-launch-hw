// 任务书 1：talker
//   - 向 topic（默认 chatter）以 1 Hz 发布 "hello <计数>" 字符串；
//   - 发满 10 条后自己退出进程（退出码 0），用于触发 launch 的 OnProcessExit 事件。
//
// 三个参数（默认值就是任务书要求的行为，参数化只是为了复用）：
//   count          发多少条后退出（默认 10）
//   rate_hz        发布频率（默认 1.0）
//   message_prefix 消息前缀（默认 "hello"）
// chain.launch.py 会用它的一份"实例"在 monitor 启动后再补发一批消息，验证 monitor 的写文件功能。
//
// QoS 设计说明：
//   使用 KeepLast(10) + TRANSIENT_LOCAL（DDS 的"锁存/持久"语义）。
//   注意 TRANSIENT_LOCAL 只能让"publisher 还活着时"迟加入的订阅者补收历史样本；
//   一旦 talker 进程退出，样本随 DataWriter 一起销毁，后启动的 monitor 依然收不到
//   —— 这就是 chain.launch.py 里必须补发一批消息的原因（见该文件注释）。

#include <algorithm>
#include <chrono>
#include <memory>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

namespace
{
constexpr int kDefaultMessageCount = 10;                     // 总共发 10 条
constexpr double kDefaultRateHz = 1.0;                       // 1 Hz
constexpr std::chrono::seconds kWaitForSubscriberTimeout{5};  // 等订阅者最多 5 s
}  // namespace

class Talker : public rclcpp::Node
{
public:
  Talker()
  : Node("talker")
  {
    count_ = this->declare_parameter<int>("count", kDefaultMessageCount);
    rate_hz_ = this->declare_parameter<double>("rate_hz", kDefaultRateHz);
    message_prefix_ = this->declare_parameter<std::string>("message_prefix", "hello");

    if (rate_hz_ <= 0.0) {
      RCLCPP_WARN(this->get_logger(), "[talker] rate_hz=%.3f 非法，改用 1.0 Hz", rate_hz_);
      rate_hz_ = 1.0;
    }

    rclcpp::QoS qos(rclcpp::KeepLast(static_cast<size_t>(std::max(count_, 1))));
    qos.transient_local();  // 见文件头的 QoS 设计说明

    publisher_ = this->create_publisher<std_msgs::msg::String>("chatter", qos);
  }

  // 等订阅者完成 DDS 匹配再开始发，避免第一条消息因为"发现延迟"而丢掉。
  void wait_for_subscriber()
  {
    const auto deadline = std::chrono::steady_clock::now() + kWaitForSubscriberTimeout;
    while (rclcpp::ok() && publisher_->get_subscription_count() == 0 &&
      std::chrono::steady_clock::now() < deadline)
    {
      std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }

    if (publisher_->get_subscription_count() == 0) {
      RCLCPP_WARN(this->get_logger(),
        "[talker] 等待订阅者超时，仍然开始发布（当前没有订阅者，消息不会被任何人收到）");
    } else {
      RCLCPP_INFO(this->get_logger(),
        "[talker] 已发现订阅者，开始以 %.1f Hz 发布，共 %d 条", rate_hz_, count_);
    }
  }

  void run()
  {
    wait_for_subscriber();

    const auto period = std::chrono::duration<double>(1.0 / rate_hz_);
    for (int i = 0; i < count_ && rclcpp::ok(); ++i) {
      std_msgs::msg::String msg;
      msg.data = message_prefix_ + " " + std::to_string(i);

      publisher_->publish(msg);
      RCLCPP_INFO(this->get_logger(),
        "Publishing: '%s'  (%d/%d)", msg.data.c_str(), i + 1, count_);

      if (i + 1 < count_) {
        std::this_thread::sleep_for(period);
      }
    }
  }

private:
  int count_{kDefaultMessageCount};
  double rate_hz_{kDefaultRateHz};
  std::string message_prefix_{"hello"};
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr publisher_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  {
    auto node = std::make_shared<Talker>();
    node->run();

    if (rclcpp::ok()) {
      RCLCPP_INFO(node->get_logger(), "[talker] 已发满给定条数，主动退出（exit code 0）");
    }
  }  // 先销毁节点，再 shutdown，保证资源释放顺序干净

  rclcpp::shutdown();
  return 0;
}
