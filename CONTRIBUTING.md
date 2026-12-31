# 参与课序开发

欢迎反馈问题、改进文档或提交代码。请将 Pull Request 发往 [ZHANGYC6407/GDUT-Course-Assistant](https://github.com/ZHANGYC6407/GDUT-Course-Assistant) 的 `main` 分支。

## 反馈问题

在 [Issues](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/issues) 搜索相似问题。新建反馈时，请说明程序版本、系统版本、复现步骤、预期结果和实际表现。

请用虚构数据举例。不要提交真实学号、姓名、密码、Cookie、登录票据、完整日志或网络抓包。截图请先遮盖个人信息和地址栏参数。涉及安全漏洞时，请参阅[安全报告指引](SECURITY.md)，避免公开披露细节。

## 在 Windows 上运行源码

准备 Git 和 Python 3.11 x64。获取源码后，在项目根目录打开 PowerShell。安装依赖需要连接 PyPI 和 GitHub。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m gdut_course_grabber
```

程序会打开本地页面。按 Ctrl+C 可停止服务。每次新开终端运行源码前，重新设置 `$env:PYTHONPATH`。

## 测试与打包

在项目根目录执行自动化测试，再离线检查页面资源和本地接口。

```powershell
.\.venv\Scripts\python.exe -m pytest -q
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m gdut_course_grabber --self-test
```

测试使用模拟响应和本机回环服务。修改认证或定时逻辑时，可参考[会话测试](tests/test_session.py)和[任务测试](tests/test_tasks.py)，覆盖会话失效、人工验证、超时和取消等情况。自动化测试中请勿使用真实教务账号，也不要向学校提交选课请求。

需要验证 Windows 打包时，运行 `.\scripts\build.ps1`。脚本会执行测试、更新第三方许可说明、打包并自检，在 `dist` 下生成 EXE、ZIP 和 SHA-256 校验文件。提交前请检查生成的变更，避免把构建产物带入源码提交。

## 提交变更

提交标题请简短，细节放在正文中。一个 Pull Request 尽量聚焦一个问题。写明改动原因、影响范围、验证结果和未验证的部分。界面改动可附脱敏截图。

课序基于 [GDUTMeow/gdut-course-grabber v3.5.1](https://github.com/GDUTMeow/gdut-course-grabber/tree/v3.5.1) 修改，沿用 [AGPL-3.0](LICENSE)。请保留[原作者署名](NOTICE.md)，确认有权按项目许可提交贡献。引入第三方代码、字体或图标时，请注明来源及许可。
