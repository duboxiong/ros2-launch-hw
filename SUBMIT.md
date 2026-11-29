# 提交到 GitHub 的自检表

仓库根目录就是工作空间根目录（`src/` 在根下），所以**别人 clone 下来直接 `colcon build` 就能编译**，
不需要再找路径。这一条是老师最在意的。

## 一、提交前逐项打勾

- [ ] 目录结构是 `src/demo_nodes_cpp`、`src/demo_monitor`、`src/demo_bringup`，**没有多余一层目录**
- [ ] 仓库里**没有** `build/`、`install/`、`log/`（`git status` 里看不到它们）
- [ ] 仓库里**没有** `.zip` 文件
- [ ] 仓库里**没有** `__pycache__/`
- [ ] `screenshots/` 里 7 张必需截图齐全，文件名和 [screenshots/README.md](screenshots/README.md) 一致
- [ ] `README.md` 顶部填好了姓名 / 学号 / 班级
- [ ] `colcon build --symlink-install` 通过，且无 warning
- [ ] `basic.launch.py`：10 条消息、两个进程都自己退出
- [ ] `chain.launch.py`：四条事件齐全，约 24 秒自动结束，**全程没有 Ctrl+C**
- [ ] `monitor_demo.launch.py` + `cat monitor_log.txt`：10 行内容（验收第 4 条）
- [ ] README 的 §0 里写清了「monitor 选自退出条件（1）15 秒」「listener 用方案 A」——
      补充说明明确要求"在 README 里说明你选了哪种"
- [ ] **换一个目录重新 clone 下来，再 build 一次也能过**（这一步最能证明仓库自洽）

## 二、本地最后一次检查

```bash
cd ~/launch_task_ws
git status                       # 只应看到源码、README、docs、screenshots 的改动
git ls-files | head -50          # 列出真正被跟踪的文件，逐个确认没有垃圾
du -sh .git                      # 超过 50 MB 就要警惕是不是误提交了大文件
git ls-files | wc -l             # 文件数量，正常在 20~30 个量级
```

如果发现不该提交的东西已经进了暂存区：

```bash
git rm -r --cached build install log __pycache__
git commit -m "chore: 移除构建产物"
```

如果已经 push 出去了才发现，加 `.gitignore` 后重复上面两步再 push 一次即可
（历史里还留着，但老师一般只看最新文件；真要清历史见第三节）。

## 三、几个容易踩的坑

| 现象 | 原因 | 处理 |
|---|---|---|
| `push` 提示 `Support for password authentication was removed` | GitHub 早就不收账号密码了 | 改用 PAT（Settings → Developer settings → Personal access tokens → Fine-grained，勾选该仓库 Contents: Read and write）或 SSH key |
| 仓库 200 MB，`push` 卡住 | 把 `build/ install/ log/` 提交了 | `git rm -r --cached ...` + 提交 `.gitignore`；历史太大就用 `git filter-repo --path build --invert-paths` 或干脆新建仓库重推 |
| `remote: error: File xxx is 105.00 MB; exceeds GitHub's file size limit` | 单文件超 100 MB | 删掉它（本作业不存在这种文件，通常是误传的模型/数据集/压缩包） |
| `git push` 连不上 / 超时 | 国内直连不稳 | 开代理后 `git config --global http.proxy http://127.0.0.1:7890`（端口按你的代理软件填），或走 SSH over 443 |
| 明明改了文件，`git status` 却说没有变化 | 改的是 `install/` 里的副本 | 永远改 `src/` 下的文件 |
| Ubuntu 下脚本报 `bad interpreter: /usr/bin/env python3^M` | 从 Windows 拷过来带了 CRLF | `git config --global core.autocrlf input`，必要时 `dos2unix` |
| 老师 clone 下来 `colcon build` 失败 | 仓库里少了某个包 / 多了一层目录 | 必定是目录结构错了，按第一节第一条核对 |
| 老师问"你选的是哪个自退出条件" | 补充说明要求写清 | README §0 有对照表：条件（1）15 秒 + 方案 A |

## 四、发给老师 / 学长的提交消息（直接改占位符）

> 老师好，ROS2 Humble Launch 作业已提交到：
> `https://github.com/<你的用户名>/<仓库名>`
>
> 已按《关于 monitor 与 chain 事件链的补充说明》调整，README 第 0 节有逐条对照：
> - monitor 自退出：选**条件（1）运行满 15 秒**（参数 `lifetime_sec`，默认 15.0），原因是 chain 里 monitor 收不到消息，
>   条件（2）会导致它永不退出、事件链挂住
> - 关闭 listener：用**方案 A**，listener 自己数满 10 条消息后 `return 0`，launch 不做关闭动作
> - monitor 写文件：按补充说明第 3 条，验证挪到 `monitor_demo.launch.py`（talker + monitor 同时跑）；
>   `chain.launch.py` 只验证 monitor 的启动/关闭日志与事件链
> - SIGINT：monitor 打印 `shutting down gracefully` 后主动 `rclcpp::shutdown()` 并退出（exit code 0），
>   `OnProcessExit` 能正常触发
>
> - 三个功能包：`src/demo_nodes_cpp`（talker/listener）、`src/demo_monitor`（monitor）、`src/demo_bringup`（6 个 launch 文件）
> - 仓库根目录即工作空间根，`colcon build --symlink-install` 可直接编译通过（已在新目录 clone 后验证）
> - 基础任务：`ros2 launch demo_bringup basic.launch.py`
> - 核心任务：`ros2 launch demo_bringup chain.launch.py`（四条事件自动跑完并退出，约 24 秒，无需 Ctrl+C）
> - 写文件验证：`ros2 launch demo_bringup monitor_demo.launch.py` + `cat monitor_log.txt`
> - 进阶任务：`monitor_delay:=3.0`、`chain_ns.launch.py`（命名空间 `/demo`）、`use_logger:=true/false`
> - 挑战任务：`bringup_all.launch.py`（IncludeLaunchDescription 复用 basic），调研说明见 `docs/07_launch事件机制_vs_生命周期节点.md`
> - 运行截图在 `screenshots/`，`README.md` 里有完整的复现步骤和验收对照表
