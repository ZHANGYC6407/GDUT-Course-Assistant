## 课序 4.0.1 · Windows x64

[下载 Windows 压缩包](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/download/v4.0.1/GDUT-Course-Assistant-v4.0.1-Windows-x64.zip) · [SHA-256 校验文件](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/download/v4.0.1/SHA256SUMS.txt) · [使用指南](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/blob/main/docs/guide.md)

**本版基于 [GDUTMeow/gdut-course-grabber v3.5.1](https://github.com/GDUTMeow/gdut-course-grabber/tree/v3.5.1) 修改，由 ZHANGYC6407 独立发布。** 感谢原作者与所有贡献者。课序为非官方社区软件，不代表学校或上游团队。

### 使用前请读

- 请遵守学校当期规定，只使用本人账号。未确认允许自动提交时，请通过教务系统手动选课。
- **确认启动会提交真实申请。** 优先模式仍可能依次选中多门课程，请只加入确实想选的课程。
- **关掉浏览器不会停止已启动的任务。** 请在任务页停止。停止不能撤回已经发出的申请，删除任务也不会退课。
- 本版通过离线测试、模拟界面操作和 Windows 打包自检。已通过匿名页面验证误报修复，未用真实教务账号验证登录、隔夜运行或提交选课。软件按现状提供，不保证选课成功，最终结果以教务系统为准。

### 本版变化

- 修复普通教务登录页面的验证码占位文字导致的误报。学校确实要求人工验证时仍会停止。
- 放宽登录连接超时，区分统一认证、教务登录和课程查询阶段。仅首次加载登录页连接超时时重试一次，不重复发送密码。
- 登录框增加学校网页入口。网页与助手会话独立，若验证无法完成，请在官方网页办理。

### 安装与校验

下载 `GDUT-Course-Assistant-v4.0.1-Windows-x64.zip`，核对 SHA-256，解压到全新目录，双击 `GDUTCourseAssistant.exe`。本版未使用代码签名证书。请保留控制台窗口，保持电脑唤醒并联网。

校验值见同页的 `SHA256SUMS.txt`。

[免责声明](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/blob/main/DISCLAIMER.md) · [隐私说明](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/blob/main/PRIVACY.md) · [安全反馈](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/security/policy)

本版沿用 [AGPL-3.0](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/blob/v4.0.1/LICENSE)。[获取本版对应源码及构建脚本](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/tree/v4.0.1) · [原作者与修改记录](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/blob/main/NOTICE.md)
