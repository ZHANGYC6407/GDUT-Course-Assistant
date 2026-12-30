# 课序 · GDUT Course Assistant

用于 Windows 的广东工业大学选课助手。可以浏览公选课、查看上课安排、按优先级整理清单，并在指定时间执行已确认的选课任务。

**本项目由 [GDUTMeow/gdut-course-grabber v3.5.1](https://github.com/GDUTMeow/gdut-course-grabber/tree/v3.5.1) 修改而来。** 由 [ZHANGYC6407](https://github.com/ZHANGYC6407) 独立维护，版本号仅适用于此仓库。项目与原维护团队及广东工业大学均无官方隶属关系。

[下载 Windows x64 版](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/tag/v4.0.0) · [本版源码](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/tree/v4.0.0) · [修改与署名](NOTICE.md) · [报告问题](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/issues)

![课序概览，包含选课清单、会话状态和定时任务](docs/overview.png)

## 快速使用

1. 在发布页下载 `GDUT-Course-Assistant-v4.0.0-Windows-x64.zip`，解压到单独目录。双击 `GDUTCourseAssistant.exe`，保留控制台窗口。若浏览器没有自动打开，复制控制台中的本地地址。
2. 点击“登录教务系统”，使用本人学号和统一认证密码。助手会通过只读课程查询确认登录。无需另开教务网页或粘贴 Cookie。
3. 在“课程浏览”中搜索课程名称，点击课程查看上课安排。点击“加入”后进入“选课清单”，用上下箭头调整顺序。
4. 点击“创建任务”，选择定时或手动启动。定时时间按电脑本地时区显示。**保存只创建任务，还要在“定时任务”中点击“启动”并确认。** 手动任务确认后会立即检查会话并尝试提交。
5. 在任务卡片查看每门课的处理结果。需要停止时点“停止”。删除任务不会退课。提交结果不明确时，请先到教务系统核对课表。

请遵守学校选课规定。仅在允许的时间和范围内使用，最终结果以教务系统为准。

## 会话续期与定时运行

- 助手接收服务器签发的新 Cookie。查询课程或预检明确返回登录失效时，会通过统一认证尝试重新登录一次，随后重试原只读请求。会话详情展示上次检查时间和重新认证次数。次数只统计重新认证后查询成功的情况。
- 定时任务提前 **5 分钟**做一次只读预检。不足 5 分钟时立即预检，再等到指定时刻执行。提交前距离上次成功检查超过 60 秒会重新检查。等待期间不会定时向学校发送保活请求。
- 验证码、短信确认或再次认证失败时需人工处理。网络超时、返回异常或提交结果未知时，请核对实际课表。助手不会自动重复提交结果不明的请求。
- 启用有限重试时，若教务系统明确回复未到选课时间，单门课程最多再试两次，至少间隔 5 秒和 10 秒。若预检遇到临时网络错误，且计划开始前仍有足够时间，可在 10 秒后再检查一次。
- 同一账号只能启动一个任务。按优先级模式会先处理前一门课程的有限重试。普通模式会按顺序处理其余课程再回到需重试的课程。
- 请保持电脑唤醒、联网，避免在其他设备上重新登录。超过计划开始时间 1 分钟仍未开始的任务需要重新设置时间。实时会话策略由学校决定，无法保证隔夜执行或选课成功。

## 本地数据

本版服务仅监听 `127.0.0.1`。账号、密码、会话和任务只在程序运行期间保留，不导入旧版的账号或配置。**关闭控制台或重启电脑会清空这些信息。** 未保存为任务的选课清单仅存在于当前页面，刷新页面后会清空。主题偏好由浏览器保存。

仅在自己的可信电脑上运行。即使只监听本机，也应避免让其他本地程序或用户访问运行中的助手。请勿在问题反馈中附上密码、学号、Cookie、登录票据或完整日志。

## 从源码运行

使用 Windows x64、Git 和 Python 3.11。下列命令在项目根目录的 PowerShell 中执行。依赖清单固定了本版测试的版本，安装需要访问 PyPI 和 GitHub。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m gdut_course_grabber
```

`--port 5000` 可以指定本地端口，`--no-browser` 关闭自动打开浏览器，`--self-test` 执行离线资源和接口自检。

### 测试与打包

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\scripts\build.ps1
```

测试使用模拟认证、模拟响应和本地回环服务，不连接真实教务账号。构建脚本生成 `dist` 内的单文件程序、Windows 压缩包和 SHA-256 校验值。发布版未使用代码签名证书。若需验证下载内容，可用 `Get-FileHash` 计算压缩包的 SHA-256，与同一发布页的 `SHA256SUMS.txt` 比对。

## 来源与许可

沿用 [AGPL-3.0](LICENSE)。感谢原作者和贡献者。依赖 [GDUTMeow/gduter-py](https://github.com/GDUTMeow/gduter-py/tree/66472a86093785680e6abde75d3ca2d92eccc4b7) 完成统一认证。界面导航参考 [Apple 人机界面指南](https://developer.apple.com/design/human-interface-guidelines/sidebars)，图标使用 [Lucide](static/img/LUCIDE-LICENSE.txt)。第三方许可见 [THIRD-PARTY.txt](THIRD-PARTY.txt)。
