<p align="center">
  <img src="static/img/mark.svg" width="76" alt="">
</p>
<h1 align="center">课序 · GDUT Course Assistant</h1>
<p align="center">广东工业大学选课助手 · 非官方社区版</p>

<p align="center">
  <a href="docs/verification.md"><img src="https://img.shields.io/github/checks-status/ZHANGYC6407/GDUT-Course-Assistant/v4.0.1?label=Build%20%26%20Release&amp;logo=github&amp;logoColor=white" alt="Build &amp; Release · v4.0.1"></a>
  <a href="docs/guide.md"><img src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-0078D4" alt="Platform · Windows 10/11 x64"></a>
  <a href="https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/latest"><img src="https://img.shields.io/github/v/release/ZHANGYC6407/GDUT-Course-Assistant?label=release&amp;color=219653" alt="最新发布版本"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL--3.0-0078D4" alt="License · AGPL-3.0"></a>
  <a href="PRIVACY.md"><img src="https://img.shields.io/badge/Privacy-%E4%B8%8D%E5%AD%98%E5%82%A8%E6%98%8E%E6%96%87%E5%AF%86%E7%A0%81-171e30" alt="Privacy · 不存储明文密码"></a>
</p>

<p align="center">
  <a href="https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/latest"><strong>下载最新版</strong></a>　·　
  <a href="docs/guide.md">使用指南</a>　·　
  <a href="DISCLAIMER.md">免责声明</a>　·　
  <a href="PRIVACY.md">隐私说明</a>　·　
  <a href="LICENSE">AGPL-3.0</a>
</p>

课序在本机运行，可以查询公选课、查看上课安排、整理选课清单，并按你确认的时间提交选课申请。由 [ZHANGYC6407](https://github.com/ZHANGYC6407) 在 [GDUTMeow/gdut-course-grabber v3.5.1](https://github.com/GDUTMeow/gdut-course-grabber/tree/v3.5.1) 基础上独立维护。

> [!IMPORTANT]
> **确认启动会向教务系统提交真实申请。** 请先查阅[学校教务处](https://jwc.gdut.edu.cn/)当期选课通知。仅使用本人账号，在学校允许的范围内操作。若当期规则禁止或未明确允许自动提交，请使用教务系统手动选课。
>
> **清单里的每门课都可能被选中。** 优先模式只改变处理顺序。若两门课只想选一门，清单里只保留要提交的那一门。

![课序首页，显示选课清单、会话检查结果和定时任务](docs/overview.png)

**v4.0.1** 修复普通登录页误报验证码的问题。遇到真正的人工验证时，请通过学校网页办理。

## 第一次使用

1. **下载并解压。** 在 [v4.0.1 发布页](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/tag/v4.0.1) 下载文件名以 `Windows-x64.zip` 结尾的压缩包。[核对 SHA-256](docs/guide.md#下载与校验) 后解压到新目录，双击 `GDUTCourseAssistant.exe`。
2. **登录并核对课程。** 保留控制台窗口，在本机页面登录学校统一认证账号。搜索课程，点击名称查看上课安排，核对课程编号、教师和时间后加入清单。无需手动填写 Cookie。
3. **保存再启动。** 在“选课清单”里创建任务。保存后到“定时任务”点击“启动”，再次核对账号、课程和本机时间。手动任务在确认后立即检查登录并尝试提交。
4. **核对结果。** 查看每门课的处理结果，并到教务系统确认最终课表。若显示“结果待确认”，先查课表，再决定是否重置。

> [!WARNING]
> **关闭网页不会停止已启动的任务。** 请在任务页点“停止”。停止无法撤回已送出的申请，删除任务也不会退课。退出控制台会终止本机程序，清空登录状态和任务。

## 自动续期能做什么

定时任务提前 **5 分钟**检查登录状态。查询或预检收到明确的会话失效提示时，助手尝试一次统一认证，使用服务器签发的新会话重试读取。等待期间不会持续向学校发送保活请求。

| 看到的状态 | 建议操作 |
| --- | --- |
| 检查通过 | 查看检查时间。网络或登录状态随后仍可能变化。 |
| 需要验证 | 按学校要求本人完成验证，再检查会话。 |
| 连接超时 | 检查网络。仅凭超时无法判断 `JSESSIONID` 是否过期。 |
| 结果待确认 | 核对教务课表，避免重复提交。 |

v4.0.1 已完成离线测试和 Windows 打包自检，尚未使用真实教务账号验证隔夜续期或实际选课。请保持电脑唤醒、联网，并预留手动处理时间。详见[定时、重试与常见问题](docs/guide.md)。

## 隐私与反馈

本版只监听 `127.0.0.1`。助手在运行期间使用账号凭据完成统一认证，不主动把密码或会话写入账号文件。请使用可信的个人电脑，勿将本地端口转发给他人。详见[数据处理与隐私说明](PRIVACY.md)。

- [反馈普通问题或功能建议](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/issues/new/choose) · 只提供脱敏信息，切勿上传学号、Cookie、请求地址或完整日志。
- [私密报告安全漏洞](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/security/advisories/new) · 请先阅读[安全说明](SECURITY.md)。
- [源码运行、测试和贡献](CONTRIBUTING.md) · [获取 v4.0.1 对应源码](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/tree/v4.0.1)

## 免责声明与开源许可

项目由社区独立维护，未经学校或上游团队官方发布。软件按现状提供，不保证可用性、准时执行、会话有效期或选课成功。请以学校规定和教务系统记录为准。详见[免责声明](DISCLAIMER.md)。

沿用上游 [GNU AGPL v3.0](LICENSE)。再发布或提供修改版网络服务前，请阅读[源码提供与署名说明](NOTICE.md)。感谢上游作者、[gduter-py](https://github.com/GDUTMeow/gduter-py/tree/66472a86093785680e6abde75d3ca2d92eccc4b7) 和 [Lucide](static/img/LUCIDE-LICENSE.txt) 贡献者。另见[第三方许可](THIRD-PARTY.txt)。
