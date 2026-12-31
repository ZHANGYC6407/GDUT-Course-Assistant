# v4.0.1 发布验证

首页的 **Build & Release** 徽章读取 [v4.0.1 对应提交的状态](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/commit/defdddb896f740b8f55f180bd3d25913c59fc5d3)。状态来自本地 Windows x64 构建和发布检查，未使用 GitHub Actions。验证范围仅限这个发行版本。

| 检查 | 结果 |
| --- | --- |
| 源码 | 与 [v4.0.1 标签](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/tree/v4.0.1) 一致 |
| 离线测试 | 35 项通过，包含登录页识别、会话续期、任务调度及本地接口 |
| Windows 压缩包 | 解压出的程序与构建产物一致，版本为 4.0.1，离线自检通过 |
| 发布校验 | GitHub 上的压缩包和校验文件均与本地 SHA-256 一致 |

[下载 v4.0.1](https://github.com/ZHANGYC6407/GDUT-Course-Assistant/releases/tag/v4.0.1) 后可按[校验指南](guide.md#下载与校验)复核。压缩包 SHA-256 如下。

```text
15e28dce1bd4b2ff4478bb849e252ec8460277af9a6f510546f084820d61a23b
```

平台徽章表示目标系统。测试未覆盖所有 Windows 版本，未使用真实教务账号提交选课。请以学校当期规定和教务系统记录为准。
