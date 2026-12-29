# Changelog

本项目的所有变更记录在此。版本号以根目录 `VERSION` 为准。

## 1.3.4 - 2026-12-29

### Changed

- PHP 8.5 / 8.6 兼容性验证：全部 PHP 测试套件在 PHP 8.5.6 通过（共 921 项断言），PHP 8.6.1 容器同样 0 失败；GitHub Actions 测试矩阵扩展为 PHP 8.3 / 8.5 / 8.6。
- ThinkPHP 8 适配验证：`extra.think.services` 自动发现 `ThinkPHPService`，干净 TP8 应用中 `php think service:discover` 正常退出，`/apidoc` 路由与控制器可正常启动。
- 文档与静态站点同步 1.3.4：更新 PHP 版本要求、ThinkPHP 接入说明、测试规模与版本记录。

### Fixed

- `tests/debug.php` 在 PHP 8.5+ 不再调用已弃用的 `ReflectionMethod::setAccessible()`，消除 E_ALL 下的弃用告警（仍兼容 PHP 8.0）。

## 1.3.3 - 2026-12-29

### Security

- 管理接口改为 fail closed：全局鉴权关闭时，分享 CRUD、缓存清理/预热、生成器等管理路由统一返回 401，不再对匿名开放；`uiExportAllData` 的 owner-key 导出保留分享 token 流程。
- `apiMenus` / `uiMenus` 与 legacy 生成器响应移除应用密码明文，仅保留 `hasPassword` 标记；全局鉴权关闭时匿名 `allApiMenus` 不再返回受密码保护的应用菜单。
- `allApiMenus` 与 `uiExportAllData` 保持一致：全局鉴权关闭时过滤受保护应用。

### Fixed

- `getApiDetail` 在类内方法无 apidoc 注解时不再把 `false` 当数组使用，返回 412 `apiKey not found`。
- `RefResolver` 修复同一外部定义文件先 `resolve()` 后 `expand()` 被误判为循环引用、导致 schema 变空的问题。
- `BaseService::initConfig()` 不再用框架表前缀覆盖显式配置的 `database.prefix`。
- `Cache::getCacheKey()` 使用原始键名计算哈希，含 `..` 的键不再碰撞；`Cache::set()` 修复并发首次建目录时的 `mkdir` 竞态警告。
- 调试流式会话索引写入/释放加锁，修复并发 `debugStart` 下 `max_sessions` 可被绕过、会话索引丢失的问题。
- `Helper::handleArrayParams()` 允许配置项省略 `desc`/`title`，不再产生未定义下标警告。
- 移除没有适配器的 thrift/hessian 定义格式声明与 `ProtoAdapter` 死代码；未支持格式的错误信息仍保留文件扩展名。

### Changed

- `composer.json` 声明 `ext-mbstring`，并建议 `ext-iconv`。
- 新增 GitHub Actions 测试工作流，运行全部 PHP 测试、契约检查与站点构建测试。
- 文档与静态站点同步 1.3.3：说明管理端鉴权要求与密码脱敏行为。

## 1.3.2 - 2026-12-29

### Fixed

- `Controller::init()` 将 `token`、`appKey`、`shareKey`、`key`、`password`、`path` 等标量控制参数统一转为字符串，非标量按空值处理，避免数组/对象入参在各路由触发 strict_types TypeError 与 500。
- 代码模板 `renderCode()` 容忍非数组 `selected`/`form` 与非标量 `selected` 项；legacy 生成器在 `index`、`form`、`tables`、`files` 畸形时返回参数错误而不是 TypeError，并避免写出异常文件。
- 分享相关入口校验 `shareKey`、`token`、`index` 类型，`appKeys`/`apiKeys` 统一按数组处理，防止非法缓存数据或请求参数引发类型错误。
- `ParseApiMenus::scanDir()` 在配置缺少 `definitions` 时不再产生未定义下标警告。
- 为以上畸形参数场景补充回归断言。

## 1.3.1 - 2026-12-29

### Fixed

- `Cache::increment()` 现在遵守默认过期时间，登录限流计数文件不再永久残留。
- `JsonSchemaValidator` 的 `const` 比较改为严格类型比较。
- 修复畸形 POST 请求体、非数组 `request_params`、非标量 `path` 与数组/字符串 `pageIndex` 引发的 TypeError/500，统一按请求参数约定处理。
- `Cache::set()` 改用唯一临时文件，避免并发写入共用 `.tmp` 的竞态。
- 更新调试脚本中已过期的 scope 拒绝断言，并为上述修复补充回归断言。

## 1.3.0 - 2026-11-05

### Security

- 认证启用时拒绝示例默认 `auth.password` / `auth.secret_key`，避免公开默认凭据被直接使用。
- token 改为 HMAC-SHA256 签名（nonce + 口令证明 + 过期时间），不再使用可逆的 MD5 混淆；升级后旧 token 失效，需要重新登录。
- 新增登录限流 `auth.login_rate_limit`（默认 20 次/分钟/IP，0 关闭），分享密码登录同样受限；`Cache::increment()` 使用文件锁保证并发下计数准确。
- UIC-1 明文密码登录默认要求 HTTPS（`auth.require_https`，回环地址例外；反代可设 `auth.trust_proxy`）。
- 调试中继不再向客户端回显内部解析异常；站点移除无 SRI 的外部统计脚本。

## 1.2.1 - 2026-10-27

### Fixed

- SECURITY: `hls` is now consistently a browser-mode protocol in UIC/legacy
  detail; HLS remains a registered driver for explicit relay use, but the
  default HLS panel no longer reports `relay-unary`. Documentation reflects the
  same behavior. `Debug`-annotated HTTP relay endpoints are unaffected.
- 文档：README、`docs/ATTRIBUTES.md`、多语言站点与协议/架构图片更新到
  27 个调试驱动、9 种定义格式与 UIC-1 完整状态。

### Added

- UIC-1 `/ui/v1` 统一契约完整实现：`capabilities` / `config` / `menus` / `detail` / `docMenus` / `docDetail` / `verifyAuth`，调试入口 `debugSend` / `debugStart` / `debugPoll` / `debugStop`，分享 CRUD、缓存清理/预热、`exportAllData`。
- 新增 15 个协议调试驱动：`thrift`、`dubbo`、`http2`、`http3`、`kafka`、`amqp`、`xmpp`、`dnp3`、`iec104`、`bacnet`、`opcua`、`rtp`、`rtcp`、`rtmp`、`lwm2m`；调试驱动总数达到 27 个。
- 声明式生成器 `/ui/v1/generator`：只读取 `ui_generator` 配置在内存中渲染，不执行 middleware、不写文件、不建表；legacy `/generator` 保留原行为。
- 协议定义解析覆盖 9 种格式：proto、WSDL/XSD、GraphQL SDL、OpenAPI、AsyncAPI、JSON Schema、JSON-RPC、XML-RPC、OData EDMX。
- 新增 `VERSION` 与 `.github/workflows/release.yml`：push main 或手动触发时读取 `VERSION`，创建 `v1.2.0` tag 与 GitHub Release。
- 同一份 apidoc-ui Vue 构建可通过 UIC-1 服务 PHP / Go / Rust；文档补充部署、能力协商与生成器说明。

### Changed

- README 与多仓库站点文档更新为完整状态：Go 服务端执行器、Rust 定义解析与 Vue UI、三端共用 UI。
- `composer.json` 描述与关键词补充 UIC-1、协议驱动与定义格式。

### Fixed

- DNP3 修正 IIN 位解析与帧处理，并对解析出的点数量设置 10,000 上限。
- BACnet 修正前缀与帧边界处理。
- IEC 104 对序列 ASDU 解析行数设置 10,000 上限，避免小帧放大。
- 协议中继补齐 SSRF 守卫、TLS 下限、解析器资源上限与鉴权边界；`hls` 不再声明为服务端中继能力。
