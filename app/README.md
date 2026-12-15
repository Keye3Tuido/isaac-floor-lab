# Isaac Floor Lab 网页

这是仓库根目录中独立 Python 生成器和原生 x86 验证器的本地前端。

## 使用

先在仓库根目录安装 Python 依赖、配置自己的游戏资源，然后：

```bash
cd app
npm ci
npm run dev -- --host 127.0.0.1 --port 7100
```

所有生成请求固定执行“独立生成 → 原生验证”，没有引擎选择器。开发服务器只监听本机；不会启动或修改真实游戏进程。

## 检查

```bash
npm run build
npm run test:browser
```

浏览器测试需要 Edge，或者用 `ISAAC_CHROMIUM_PATH` 指定 Chromium 可执行文件。测试地址默认为 `http://127.0.0.1:7100/`，可通过 `ISAAC_TEST_URL` 修改。

原小地图图集、角色／道具／饰品／成就图标来自用户自己的游戏文件，不包含在仓库中。未配置时会明确显示图标缺失。算法支持范围以根目录 `README.md` 为准。
