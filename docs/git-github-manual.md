# Git 与 GitHub 常用协作命令速学手册

这份文档只讲我们日常最常用的 Git/GitHub 操作，目标是让你能自己完成：拉取别人更新、创建分支、查看改动、提交代码、推送 GitHub、创建 PR、处理简单冲突。

本文直接使用你本机当前项目路径做示例：

```text
F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform
F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations
```

两个 GitHub 仓库：

```text
https://github.com/codewith1024/RPA-automation-platform
https://github.com/codewith1024/RPA-playwright-automations
```

## 1. 先进入项目目录

平台项目：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform
```

命令解释：

- `Set-Location`：PowerShell 里的“切换目录”，类似进入某个文件夹。
- 后面的路径：你要进入的项目目录。

Playwright 脚本项目：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations
```

## 2. 检查 GitHub 账号

提交前先确认当前 GitHub 登录账号。

```powershell
gh api user --jq .login
```

命令解释：

- `gh`：GitHub 官方命令行工具。
- `api user`：请求 GitHub 当前登录用户信息。
- `--jq .login`：只显示返回数据里的登录名。

期望输出：

```text
202010917129
```

再检查 Git 提交作者：

```powershell
git config user.name
git config user.email
```

命令解释：

- `git config`：查看或设置 Git 配置。
- `user.name`：提交记录里显示的用户名。
- `user.email`：提交记录里显示的邮箱。

## 3. 每次开始开发前，先同步 GitHub 最新代码

进入平台项目：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform
```

拉取最新 `main`：

```powershell
git switch main
git fetch origin
git pull --ff-only origin main
```

逐行解释：

- `git switch main`
  - `switch`：切换分支。
  - `main`：切换到主分支。
- `git fetch origin`
  - `fetch`：从 GitHub 拉取最新分支信息，但不会直接改你的本地代码。
  - `origin`：远端仓库的默认名字，也就是 GitHub 上的仓库。
- `git pull --ff-only origin main`
  - `pull`：从 GitHub 拉取代码并更新当前分支。
  - `--ff-only`：只允许“快进更新”，避免自动生成复杂的合并提交。
  - `origin`：从 GitHub 这个远端拉取。
  - `main`：拉取 GitHub 上的 `main` 分支。

一句话理解：

```text
切到 main -> 看 GitHub 有没有新代码 -> 把 GitHub 的 main 更新到本地 main
```

如果你要同步 Playwright 脚本项目：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations
git switch main
git fetch origin
git pull --ff-only origin main
```

## 4. 创建自己的开发分支

不要直接在 `main` 上开发。每做一个任务，创建一个自己的分支。

示例：你要修改 Git 文档。

```powershell
git switch main
git pull --ff-only origin main
git switch -c docs/git-manual-update
```

命令解释：

- `git switch main`：先切回主分支。
- `git pull --ff-only origin main`：确保主分支是最新的。
- `git switch -c docs/git-manual-update`
  - `switch`：切换分支。
  - `-c`：create，创建一个新分支。
  - `docs/git-manual-update`：新分支名称。

常用分支命名：

```text
docs/git-manual-update
feature/settings-page-update
feature/meituan-finance-export
fix/taobao-download-timeout
```

查看当前在哪个分支：

```powershell
git branch --show-current
```

命令解释：

- `branch`：分支相关命令。
- `--show-current`：只显示当前分支名。

## 5. 查看当前项目状态

最常用：

```powershell
git status -sb
```

命令解释：

- `status`：查看当前仓库状态。
- `-s`：short，简洁显示。
- `-b`：branch，同时显示当前分支。

常见输出：

```text
## docs/git-manual-update
 M README.md
?? docs/git-github-manual.md
```

含义：

- `M README.md`：`README.md` 被修改了。
- `?? docs/git-github-manual.md`：这是新文件，还没有被 Git 跟踪。

## 6. 查看自己具体改了什么

查看改过哪些文件：

```powershell
git diff --name-only
```

命令解释：

- `diff`：查看改动。
- `--name-only`：只显示文件名，不显示具体内容。

查看改动统计：

```powershell
git diff --stat
```

命令解释：

- `--stat`：显示每个文件增加/删除了多少行。

查看具体代码改动：

```powershell
git diff
```

查看某一个文件的具体改动：

```powershell
git diff -- docs/git-github-manual.md
```

命令解释：

- `--`：告诉 Git，后面是文件路径，不是分支名或参数。
- `docs/git-github-manual.md`：只看这个文件的改动。

## 7. 把改动加入暂存区

提交前要先 `git add`。

示例：这次只提交文档和 README。

```powershell
git add docs/git-github-manual.md README.md
```

命令解释：

- `git add`：把文件加入暂存区，表示“这些文件我要提交”。
- 后面的文件名：要提交的文件。

查看已经加入暂存区的文件：

```powershell
git diff --cached --name-only
```

命令解释：

- `--cached`：查看暂存区里的改动，也就是即将提交的内容。
- `--name-only`：只显示文件名。

查看暂存区的具体改动：

```powershell
git diff --cached
```

## 8. 提交 commit

确认暂存区没问题后提交：

```powershell
git commit -m "Update Git GitHub manual"
```

命令解释：

- `commit`：创建一次本地提交。
- `-m`：message，后面跟这次提交的说明。
- `"Update Git GitHub manual"`：提交说明。

提交说明建议写清楚这次做了什么。

好的例子：

```text
Update Git GitHub manual
Fix Taobao export retry
Add finance delivery settings
Improve platform settings page
```

不好的例子：

```text
update
fix
1
final
```

## 9. 推送到 GitHub

如果这是新分支第一次推送：

```powershell
git push -u origin docs/git-manual-update
```

命令解释：

- `push`：把本地 commit 上传到 GitHub。
- `-u`：设置当前本地分支和 GitHub 远端分支的关联关系。
- `origin`：GitHub 远端仓库。
- `docs/git-manual-update`：要推送的分支名。

以后同一个分支继续提交，再推送只需要：

```powershell
git push
```

因为第一次 `git push -u` 已经建立了关联关系。

## 10. 创建 PR

推送分支后，推荐去 GitHub 网页创建 PR。

网页操作：

1. 打开 `https://github.com/codewith1024/RPA-automation-platform`
2. 点击 `Compare & pull request`
3. Base 选择 `main`
4. Compare 选择你的分支，例如 `docs/git-manual-update`
5. 填写标题和说明
6. 点击创建 PR

也可以用命令创建：

```powershell
gh pr create --base main --head docs/git-manual-update --title "Update Git GitHub manual" --body "更新 Git 与 GitHub 常用协作命令文档。"
```

命令解释：

- `gh pr create`：创建 Pull Request。
- `--base main`：目标分支是 `main`，也就是最终要合并进去的分支。
- `--head docs/git-manual-update`：来源分支是你的开发分支。
- `--title`：PR 标题。
- `--body`：PR 描述。

打开当前 PR 页面：

```powershell
gh pr view --web
```

命令解释：

- `gh pr view`：查看当前分支对应的 PR。
- `--web`：用浏览器打开。

## 11. PR 合并后，本地怎么更新

PR 在 GitHub 上合并后，本地要同步 `main`。

```powershell
git switch main
git pull --ff-only origin main
git branch -d docs/git-manual-update
```

命令解释：

- `git switch main`：切回主分支。
- `git pull --ff-only origin main`：拉取 GitHub 最新主分支。
- `git branch -d docs/git-manual-update`
  - `branch -d`：删除本地分支。
  - `docs/git-manual-update`：要删除的分支名。

如果还想删除 GitHub 上的远端分支：

```powershell
git push origin --delete docs/git-manual-update
```

命令解释：

- `push origin --delete`：让 GitHub 删除某个远端分支。

## 12. 别人更新了项目，你怎么合并到自己的分支

场景：你正在 `feature/settings-page-update` 分支开发，别人已经把新代码合并到 `main`。

先确认自己在哪个分支：

```powershell
git branch --show-current
```

如果你有未提交改动，先提交：

```powershell
git status -sb
git add frontend/src/App.jsx frontend/src/index.css
git commit -m "Update settings page"
```

然后把 GitHub 上最新的 `main` 合进当前分支：

```powershell
git fetch origin
git merge origin/main
```

命令解释：

- `git fetch origin`：先获取 GitHub 最新信息。
- `git merge origin/main`
  - `merge`：把另一个分支的代码合并进当前分支。
  - `origin/main`：GitHub 上的 `main` 分支。

一句话理解：

```text
我还在自己的功能分支上，但是我要把 GitHub 最新 main 的代码合进来。
```

合并后检查：

```powershell
git status -sb
git diff --check
```

如果合并产生了新 commit，再推送：

```powershell
git push
```

## 13. 简单处理冲突

如果执行 `git merge origin/main` 后出现冲突，先看哪些文件冲突：

```powershell
git status
```

冲突文件里会出现：

```text
<<<<<<< HEAD
你当前分支的代码
=======
别人合入 main 的代码
>>>>>>> origin/main
```

处理方法：

1. 打开冲突文件。
2. 决定最终保留哪段代码，或者把两边代码合成正确版本。
3. 删除 `<<<<<<<`、`=======`、`>>>>>>>`。
4. 保存文件。

搜索是否还有没处理完的冲突标记：

```powershell
rg -n "<<<<<<<|=======|>>>>>>>" .
```

命令解释：

- `rg`：快速搜索文本。
- `-n`：显示行号。
- `"<<<<<<<|=======|>>>>>>>"`：搜索冲突标记。
- `.`：在当前目录下搜索。

冲突处理完后：

```powershell
git add frontend/src/App.jsx
git commit
git push
```

命令解释：

- `git add`：标记这个冲突文件已经解决。
- `git commit`：完成这次 merge 提交。
- `git push`：把解决冲突后的结果推到 GitHub。

如果你发现自己合错了，还没提交，可以取消这次合并：

```powershell
git merge --abort
```

命令解释：

- `merge --abort`：放弃当前这次 merge，回到 merge 前的状态。

## 14. 提交前最常用检查

查看当前状态：

```powershell
git status -sb
```

查看改动统计：

```powershell
git diff --stat
```

检查空格等格式问题：

```powershell
git diff --check
```

命令解释：

- `diff --check`：检查尾随空格、冲突标记等容易污染提交的问题。

平台前端检查：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\frontend
npm run lint
npm run build
```

命令解释：

- `npm run lint`：检查前端代码规范。
- `npm run build`：构建前端，确认代码能正常打包。

平台后端测试：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q
```

命令解释：

- `python.exe -m pytest`：用 Python 运行 pytest 测试。
- `-q`：quiet，简洁输出测试结果。

财务脚本测试：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\finance-processing
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q
```

## 15. 不要提交本地配置和密钥

这些文件和内容不要提交到 GitHub：

```text
.env.local.ps1
data/platform_config.json
data/logs/
outputs/
downloads/
钉钉密钥
钉钉群聊 ID
抖音 groupid
本机截图中的敏感信息
```

提交前可以用这个命令辅助检查：

```powershell
rg -n --hidden --glob '!data/**' --glob '!**/node_modules/**' --glob '!**/dist/**' --glob '!**/outputs/**' --glob '!.git/**' 'access_token=|ClientSecret|AppSecret|CorpId|API Token|chatb[0-9a-zA-Z]+|cid[A-Za-z0-9+/=]+|groupid=\d+|DingDing' .
```

命令解释：

- `rg`：搜索文本。
- `-n`：显示匹配行号。
- `--hidden`：也搜索隐藏文件。
- `--glob '!data/**'`：排除 `data` 目录。
- `--glob '!**/node_modules/**'`：排除前端依赖目录。
- `--glob '!**/dist/**'`：排除构建产物。
- `--glob '!**/outputs/**'`：排除导出文件。
- `--glob '!.git/**'`：排除 Git 内部目录。
- 最后那串正则：搜索常见密钥、群聊 ID、本机钉钉文件路径特征。
- `.`：在当前目录搜索。

如果搜到真实密钥或真实群聊 ID，先删掉，放到本机配置文件里。

## 16. 最常用命令表

| 目的 | 命令 |
| --- | --- |
| 进入平台项目 | `Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform` |
| 进入脚本项目 | `Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations` |
| 查看当前分支 | `git branch --show-current` |
| 查看状态 | `git status -sb` |
| 切到 main | `git switch main` |
| 获取 GitHub 最新信息 | `git fetch origin` |
| 更新本地 main | `git pull --ff-only origin main` |
| 创建并切换分支 | `git switch -c docs/git-manual-update` |
| 查看改了哪些文件 | `git diff --name-only` |
| 查看具体改动 | `git diff` |
| 查看改动统计 | `git diff --stat` |
| 添加文件到暂存区 | `git add docs/git-github-manual.md README.md` |
| 查看暂存区 | `git diff --cached --stat` |
| 提交 | `git commit -m "Update Git GitHub manual"` |
| 第一次推送分支 | `git push -u origin docs/git-manual-update` |
| 后续推送 | `git push` |
| 创建 PR | `gh pr create --base main --head docs/git-manual-update --title "Update Git GitHub manual" --body "更新 Git 文档。"` |
| 打开 PR | `gh pr view --web` |
| 合并 main 到当前分支 | `git merge origin/main` |
| 搜索冲突标记 | `rg -n "<<<<<<<|=======|>>>>>>>" .` |
| 取消 merge | `git merge --abort` |

## 17. 一个完整练习例子

假设你现在要提交这份 Git 文档。

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform

gh api user --jq .login

git switch main
git fetch origin
git pull --ff-only origin main

git switch -c docs/git-manual-update

git status -sb
git diff --stat
git diff -- docs/git-github-manual.md

git diff --check

git add docs/git-github-manual.md README.md
git diff --cached --stat

git commit -m "Update Git GitHub manual"
git push -u origin docs/git-manual-update

gh pr create --base main --head docs/git-manual-update --title "Update Git GitHub manual" --body "更新 Git 与 GitHub 常用协作命令文档。"
gh pr view --web
```

如果你暂时不想走 PR，而是团队允许你直接推 `main`，则流程是：

```powershell
Set-Location F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform
git switch main
git pull --ff-only origin main
git status -sb
git add docs/git-github-manual.md README.md
git commit -m "Update Git GitHub manual"
git push origin main
```

直接推 `main` 要更谨慎。多人协作时优先用 PR。

## 18. 本项目最重要的规则

- 提交前确认 GitHub 账号是 `202010917129`。
- 开发功能时优先创建分支，不要直接在 `main` 上乱改。
- 每次开始开发前先 `git pull --ff-only origin main`。
- 提交前用 `git status -sb`、`git diff --stat`、`git diff` 看清楚自己改了什么。
- 不要提交 `.env.local.ps1`、`data/`、日志、下载文件、密钥、群聊 ID。
- 平台代码提交到 `RPA-automation-platform`。
- Playwright 脚本提交到 `RPA-playwright-automations`。
- 遇到冲突不要慌，先 `git status` 看冲突文件，再手动删冲突标记。
- 不懂 rebase 就先不用；日常合并别人代码用 `git merge origin/main` 就够了。
