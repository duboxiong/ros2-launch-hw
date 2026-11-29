cmake_minimum_required(VERSION 3.8)
project(demo_bringup)

find_package(ament_cmake REQUIRED)

# 本包不放任何节点代码，只提供 launch 文件
install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
