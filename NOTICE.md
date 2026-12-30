# 来源与变更记录

课序 4.0.0 由 ZHANGYC6407 于 2026 年 12 月 31 日在 GDUTCourseGrabber v3.5.1 的基础上修改并独立发布，沿用 GNU Affero General Public License v3.0。此发行版不代表上游发布或认可。

- 上游项目为 [GDUTMeow/gdut-course-grabber](https://github.com/GDUTMeow/gdut-course-grabber)，基线提交为 [1cfea50](https://github.com/GDUTMeow/gdut-course-grabber/commit/1cfea50dd0596ba0afe3279ff4804ec412b09ff4)。
- 感谢 GamerNoTitle、ricky8955555、KeqingMoe、Ron-1337、Caramel-Tea 以及上游所有贡献者。保留上游 Git 历史和原作者署名。上游项目还致谢 [FoyonaCZY/GDUT_GrabCourse](https://github.com/FoyonaCZY/GDUT_GrabCourse)。
- 本版完整源码、界面资源、测试和构建脚本可从 [v4.0.0 对应版本](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/tree/v4.0.0) 获取。认证依赖的对应源码为 [GDUTMeow/gduter-py 66472a8](https://github.com/GDUTMeow/gduter-py/tree/66472a86093785680e6abde75d3ca2d92eccc4b7)。
- 使用 Lucide 0.468.0 的部分图标，许可随程序一同提供。课序图标和校园插画为本版新绘。PyInstaller 用于打包，相关许可见 [PyInstaller 许可说明](https://pyinstaller.org/en/stable/license.html)。

## 4.0.0 的主要改动

重做简体中文界面，新增浅色和深色主题、窄屏布局、会话状态面板、登录预检和按需会话续期。为同一账号的请求加入互斥保护，限制重试，并在每门课旁展示处理结果。移除旧版明文账号持久化、对外监听、通用存储接口和原版的自动发布工作流。更新本地 API、命令行、测试及 Windows 打包方式。

软件按现状提供，不承诺特定教务系统的可用性、会话有效期或选课结果。完整条款见 LICENSE。
