# Windows 可安装执行器方案

本文说明如何把 SpanAI 自动化平台的本机执行侧做成可安装的 Windows `.exe` 或安装包。当前建议先打包“Windows Worker/启动器”，服务器控制台继续按服务部署。

## 1. 结论

推荐架构：

```text
服务器控制台
  Linux/Windows 服务部署，负责平台页面、任务派发、记录、文件、权限

Windows 执行器安装包
  安装在同事电脑或专用执行电脑，负责本机 Chrome 登录态、Playwright 执行、文件下载、结果回传
```

不建议第一阶段把真实 Playwright 采集放进 Docker：

- 商家后台需要可见 Chrome 和本机登录态。
- 出问题时同事需要直接看到页面动作。
- Chrome Profile、钉钉密钥、账号状态不能跟镜像一起分发。
- Windows 桌面执行器更接近影刀的使用体验。

## 2. 打包目标

执行器安装包应该做到：

- 一键启动 Worker。
- 自动读取服务器地址、Worker 名称、Token、本机 Chrome Profile、钉钉配置等本地配置。
- 检查 Python/Conda/Chrome/Playwright 依赖是否可用。
- 支持开机自启或手动启动。
- 保留浏览器登录态，不因升级覆盖 Profile。
- 支持更新脚本仓库或安装新版本。
- 不把密钥、群 ID、账号、Cookie、下载文件打进安装包。

## 3. 三阶段方案

### 阶段一：启动器 exe

这是最快落地方式，适合当前开发和试运行。

形态：

- 用 PyInstaller 打一个小型 `SpanAI Worker Launcher.exe`。
- 启动器负责加载本机配置、检查环境、启动 Worker。
- 仍然使用本机已有的 `qnh-playwright` Conda 环境。
- 代码更新通过 Git 拉取或手动更新仓库。

优点：

- 实现快。
- 风险低。
- 不改变当前已跑通的执行方式。
- 便于继续调试 Playwright。

不足：

- 仍依赖本机已安装 Conda/Python/Node 等环境。
- 自动更新能力弱。

适用当前阶段。

### 阶段二：标准安装包

形态：

- 用 Inno Setup 或 NSIS 生成 `SpanAI Automation Worker Setup.exe`。
- 安装包包含 Worker 启动器、前端静态资源或本地控制页面、依赖检查脚本、服务注册脚本。
- Python 可选择继续依赖 Conda，也可以内置 Embeddable Python。
- Worker 可通过 WinSW 或 NSSM 注册为 Windows 服务，也可托盘常驻。

优点：

- 同事安装更简单。
- 可统一配置安装目录、快捷方式、开机启动。
- 更接近企业软件交付方式。

不足：

- 需要处理升级、卸载、日志目录、配置迁移。
- Playwright 和浏览器依赖仍需特别处理。

适合小范围交付给多位同事。

### 阶段三：企业级安装包和自动更新

形态：

- 代码签名。
- GitHub Releases 或内部制品库发布。
- 自动检查版本并提示升级。
- Worker 心跳上报版本、配置状态、依赖状态。
- 服务器控制台可看到各执行器在线状态和版本。

优点：

- 运维成本低。
- 适合多电脑、多业务、多同事长期使用。

不足：

- 需要版本管理、发布流水线、签名证书和灰度策略。

适合正式规模化使用。

## 4. Stage 1 推荐实现方式

新增一个轻量启动器脚本，例如：

```text
automation-platform/scripts/worker_launcher.py
```

启动器职责：

1. 读取本机配置文件。
2. 检查服务器地址和 Worker Token。
3. 检查 Python 环境。
4. 检查 Chrome 是否可用。
5. 启动 `automation_platform.worker`。
6. 将日志写到本机日志目录。
7. 异常时展示可读错误。

示例打包命令：

```powershell
python -m pip install pyinstaller
pyinstaller --onefile --name "SpanAI Worker Launcher" scripts\worker_launcher.py
```

生成结果通常在：

```text
dist\SpanAI Worker Launcher.exe
```

注意：这只是启动器，不应该把 `.env.local.ps1`、Chrome Profile、钉钉密钥、下载文件、SQLite 数据打包进去。

## 5. Stage 2 推荐安装包结构

安装后目录可以是：

```text
SpanAI Automation Worker\
  bin\
    SpanAI Worker Launcher.exe
  app\
    automation-platform\
    playwright-automations\
  config\
    worker.env
  logs\
  updates\
```

浏览器 Profile 建议放在用户数据目录或专用执行目录，不放在安装目录内，避免升级覆盖。

本机配置包含：

- server url;
- worker id;
- worker token;
- Chrome executable;
- Chrome user data dir;
- Python runtime;
- DingTalk delivery config, if delivery is local;
- output root.

配置文件必须加入安装包外部的本地可写目录，并在卸载时询问是否保留。

## 6. Server 是否也做 exe

不建议优先做。

服务器控制台更适合按服务部署：

- Linux systemd 服务；
- Windows 服务；
- 反向代理；
- 独立数据目录；
- 备份策略；
- 日志轮转。

服务器控制台不需要可见 Chrome，也不需要保存商家登录态。把它做成服务比做成桌面 exe 更稳定。

## 7. 更新机制

短期：

- 开发人员手动拉取 GitHub 更新。
- 重启 Worker。
- 平台页面查看版本和心跳。

中期：

- 发布安装包版本。
- 执行器启动时检查版本。
- 用户点击更新或管理员远程通知更新。

长期：

- GitHub Releases 或内部制品库。
- 自动下载新版本。
- 灰度更新。
- 失败自动回滚到上一版本。

## 8. 打包前检查

打包前必须确认：

- `.env.local.ps1`、`worker.env`、Token、DingTalk 信息没有被打进包。
- Chrome Profile 不在包内。
- 输出文件、日志、SQLite 数据不在包内。
- 前端构建产物是最新的。
- 平台测试通过。
- 目标 Worker 能完成一次真实或烟雾任务。

## 9. 当前推荐路线

当前阶段建议：

1. 服务器继续部署控制台。
2. 本机和同事电脑继续作为 Windows Worker。
3. 先补 Worker 心跳、版本、依赖检查和一键启动器。
4. 试运行多个迁移任务后，再做 Stage 2 安装包。
5. 正式推广前再做签名和自动更新。

这样不会破坏当前已跑通的财务采集链路，也能逐步把同事使用门槛降到接近影刀。
