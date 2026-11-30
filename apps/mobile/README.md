<div align="center">

# GrowthEvo Mobile

### One workspace. Wherever work happens.

**同一客户，同一份事实。**

GrowthEvo 的原生移动工作台，将客户洞察、增长进展与关键审批带到手机上。

[产品主页](../../README.md) · [连接工作区](#连接工作区) · [运行原生-app](#运行原生-app)

</div>

## 移动产品体验

手机不是桌面的缩小版。它让重要信息更容易被看见，让必要的操作更容易被完成。

| 工作场景 | 移动端能力 |
| --- | --- |
| Agent OS | 执行 / 策略模式、真实检查点进度、跨端历史、授权恢复与停止 |
| Customer 360 | 搜索与筛选客户、行为图、RFM、七类档案详情 |
| 客户维护 | 类型化属性编辑、营销授权、修订号冲突保护 |
| 增长驾驶舱 | 查看服务端提供的核心指标与待处理事项 |
| 活动与审批 | 查看活动状态、核查审批范围并提交授权操作 |

以下为同一产品的移动 Web 实拍，展示跨端一致的客户信息结构，并非原生 App 截图。

<table>
<tr>
<td width="33%" align="center"><img src="../../docs/assets/product/customer360-review/customer360-mobile-directory.png" alt="移动 Web 客户目录" width="100%" /><br /><b>客户目录</b></td>
<td width="33%" align="center"><img src="../../docs/assets/product/customer360-review/customer360-mobile-detail.png" alt="移动 Web 客户档案及活动图" width="100%" /><br /><b>客户洞察</b></td>
<td width="33%" align="center"><img src="../../docs/assets/product/customer360-review/customer360-mobile-demo.png" alt="移动 Web 只读演示客户" width="100%" /><br /><b>演示体验</b></td>
</tr>
</table>

<sub>Chromium 实拍 · 390 × 844 · 模拟客户数据。[截图来源](../../docs/assets/product/customer360-review/capture.json)。原生 Android / iOS 界面需单独验收。</sub>

## Agent OS · 同一任务，跨端推进

原生 App 的智能体入口连接与 Web 相同的任务 API 和持久化执行日志。执行模式可发起任务、读取实际工具步骤与审计事件、从检查点恢复或停止；策略模式可输入预算上限、主要指标与风险约束。明确授权绑定本次任务指令；修改目标撤销旧授权，草案授权不跨任务继承。完成任务或查看历史时收起输入区，突出执行结果。

网页导航或控件操作需要 Web 真实回执。App 显示等待网页确认的状态，并提供已保存的任务编号；同一身份在 Web 历史中打开该任务继续，不会伪造浏览器确认或自动审批。离开 App 页面可能中断等待，须从历史核对服务端记录。执行中进度采用约 1.2 秒轮询，打开的非终态任务详情约每 3 秒同步服务端变化，不是后台推送；已保存任务可跨设备查看，独立聊天上下文尚不跨设备同步。

## 连接工作区

桌面与原生 Expo App 使用相同的 Customer 360 API、服务端特征计算与持久化业务数据。相同 API 地址、相同经过验证的身份（issuer 与 subject）意味着相同客户数据作用域。重新进入客户页面、下拉刷新或 App 回到前台时重新读取服务端；编辑期间暂停自动刷新，旧修订号不能覆盖新变更。

明确启用 `GROWTHEVO_MODE=demo` 时，客户端读取同一只读模拟客户契约，无需 PostgreSQL。业务请求失败时不会用演示数据冒充实际记录。静态 Pages 是独立生成的演示快照，不是跨设备共享的业务数据库。

生产连接必须使用 HTTPS。原生连接控制目前接受身份提供方签发的短期访问令牌，仅保留在本次 App 会话内存中；服务端仍须验证身份。完整原生 OIDC 登录及续期、推送式实时同步尚未实现。身份绑定与复杂运营编排仍以桌面为主。

## 运行原生 App

在项目根目录运行本地演示服务：

```bash
python -m pip install -e '.[web]'
GROWTHEVO_MODE=demo growthevo-web --host 0.0.0.0 --port 8765
```

在本地可信网络中配置手机可访问的服务地址：

```bash
cd apps/mobile
npm ci
EXPO_PUBLIC_GROWTHEVO_API=http://YOUR-LAN-IP:8765 npm start
```

使用兼容当前 Expo SDK 的开发环境；如需编译原生应用，可在已配置 Android SDK 或 macOS/Xcode 的环境运行：

```bash
EXPO_PUBLIC_GROWTHEVO_API=http://YOUR-LAN-IP:8765 npm run android
# macOS + Xcode
EXPO_PUBLIC_GROWTHEVO_API=http://YOUR-LAN-IP:8765 npm run ios
```

本地 HTTP 仅允许开发构建；不要将未认证的本地服务暴露到公网。

**Transport security:** Cleartext HTTP is accepted only in development builds. Production builds require `EXPO_PUBLIC_GROWTHEVO_API` to be explicitly configured with an HTTPS API endpoint and fails closed when it is missing or insecure.实际业务模式的数据库、认证与部署配置见[部署指南](../../docs/SELF_HOSTING.md)。

## Android 原生构建

使用 JDK 17（设置 `JAVA_HOME`）以及 Android SDK Platform 36、Build Tools 36.0.0、NDK 27.1.12297006、CMake 3.22.1。设置 `ANDROID_HOME` 指向 SDK 安装目录。项目提供与 CI 一致的实际 debug APK 构建命令（在 `apps/mobile` 目录运行）：

```bash
EXPO_PUBLIC_GROWTHEVO_API=http://YOUR-LAN-IP:8765 bash scripts/build-android-debug.sh
```

默认构建 arm64-v8a 与 x86_64；CI 使用 x86_64 验证模拟器编译。此脚本仅生成开发调试 APK，不是已签名生产发布包。

## 工程与验证

Expo SDK 57 · React 19.2.x · React Native 0.86.x · TypeScript 6.x。依赖补丁更新保持 SDK 兼容；跨版本升级应作为完整的 Expo SDK 迁移处理。产品名称始终为 GrowthEvo；软件包与应用保持 1.0.0 版本元数据，不使用代际后缀作为产品名称。

```bash
npm ci
CI=1 npx expo install --check
npm run typecheck
```

共享 API 回归测试覆盖手机 API 创建、桌面读取和修改、手机刷新及陈旧修订号冲突保护。该测试与依赖/类型检查不能代替真实 Android、iOS 设备的视觉及交互验收。

---

<div align="center">

**GrowthEvo · Nightfall**

*One workspace. One source of truth.*

</div>
