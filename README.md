# MoviePilot-Plugins

> [!NOTE]
> [MoviePilot](https://github.com/jxxghp/MoviePilot) V3 第三方插件仓库

## 插件列表

#### 网盘类插件

- [本地115镜像](./plugins.v3/localmirror115/README.md)：本地媒体库实时同步到 115 网盘，并把非视频文件复制到 STRM 目录；本地实体库只读，删除进入 115 回收站。

#### 消息类插件

- [求片审批](./plugins.v3/mediarequest/README.md)：通过消息机器人求片，管理员审批后挑资源下载或建订阅，进度按求片人的偏好通知。

## 使用方法

在 MoviePilot 的“插件市场仓库地址”中加入下面的地址（多个仓库用英文逗号分隔），保存后刷新插件市场即可搜索安装：

```text
https://github.com/Smart-zsw/MoviePilot-Plugins/
```

需要 MoviePilot V3（本地115镜像需 3.2.5 及以上，求片审批需 3.3.1 及以上）。各插件的配置与注意事项见各自的说明文档，也可以在插件市场详情的“使用说明”中查看。

每个版本都以 [GitHub Release](https://github.com/Smart-zsw/MoviePilot-Plugins/releases) 压缩包发布，MoviePilot 默认优先从 Release 安装；需要时也可以在插件市场中选择历史版本安装。

## 感谢

- [MoviePilot](https://github.com/jxxghp/MoviePilot)
- [p115client](https://github.com/ChenyangGao/p115client)

## 许可证

此仓库内所有项目根据 GNU General Public License v3.0 许可证进行许可，详见 [`LICENSE`](LICENSE) 文件。
