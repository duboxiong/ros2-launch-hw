// 任务书 2：listener
//   - 订阅同一 topic，收到消息后 RCLCPP_INFO 打印；
//   - 按【老师补充说明 · 方案 A】实现退出：listener 自己数收到的消息条数，
//     数到 exit_after_msgs（默认 10，正好是 talker 的总条数）后主动退出，退出码 0。
//
// 为什么选方案 A（补充说明允许 A/B/C 三选一，详见 README §3.2）：
//   A 不依赖 launch 内部实现、不依赖 pkill / 进程名，行为完全确定；
//   B（TimerAction + pkill -INT listener）是 workaround，进程名一变就失效；
//   C（自定义事件 + 节点侧响应）要再加一套话题/服务，对本题属于过度设计。
//   方案 B 的写法仍然留在 chain.launch.py 里（listener_close_pkill:=true 可演示），方便对比。
//
// 注意：exit_after_msgs <= 0 表示"永不自己退出"（即原任务书里那个必须被被动关闭的 listener），
// 想复现原始行为可以 `ros2 run demo_nodes_cpp listener --ros-args -p exit_after_msgs:=0`。

#include <chrono>
#include <memory>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

class Listener : public rclcpp::Node
{
public:
  Listener()
  : Node("listener")
  {
    exit_after_msgs_ = this->declare_parameter<int>("exit_after_msgs", 10);

    subscription_ = this->create_subscription<std_msgs::msg::String>(
      "chatter", rclcpp::QoS(10),
      [this](const std_msgs::msg::String & msg) {this->on_message(msg);});

    RCLCPP_INFO(this->get_logger(),
      "[listener] 已启动，收到 %d 条消息后自行退出（方案 A；exit_after_msgs<=0 表示不退出）",
      exit_after_msgs_);
  }

  bool exit_requested() const {return exit_requested_;}
  size_t message_count() const {return message_count_;}

private:
  void on_message(const std_msgs::msg::String & msg)
  {
    ++message_count_;
    RCLCPP_INFO(this->get_logger(),
      "I heard: '%s'  (%zu/%d)", msg.data.c_str(), message_count_, exit_after_msgs_);

    if (exit_after_msgs_ > 0 && message_count_ >= static_cast<size_t>(exit_after_msgs_)) {
      RCLCPP_INFO(this->get_logger(),
        "[listener] 已收到 %d 条消息，达到退出条件，主动退出（exit code 0）", exit_after_msgs_);
      exit_requested_ = true;
    }
  }

  int exit_after_msgs_{10};
  bool exit_requested_{false};
  size_t message_count_{0};
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  {
    auto node = std::make_shared<Listener>();

    // 用 spin_some + 短睡眠的手写循环，而不是 rclcpp::spin()：
    // 这样"达到条件先打日志、再退出"的顺序是确定的，也不必在回调里直接调 shutdown。
    while (rclcpp::ok() && !node->exit_requested()) {
      rclcpp::spin_some(node);
      std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }

    if (node->exit_requested()) {
      RCLCPP_INFO(node->get_logger(),
        "[listener] 共收到 %zu 条消息，进程正常退出（exit code 0）", node->message_count());
    }
  }  // 先析构节点，再关 context

  rclcpp::shutdown();
  return 0;
}
