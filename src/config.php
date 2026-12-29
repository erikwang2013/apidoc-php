<?php
return [
    // （选配）文档标题，显示在左上角与首页
    'title'              => 'Apidoc',
    // （选配）文档描述，显示在首页
    'desc'               => '',
    // （必须）设置文档的应用/版本
    'apps'           => [
        [
            // （必须）标题
            'title'=>'Api接口',
            // （必须）控制器目录地址
            'path'=>'app\controller',
            // （必须）唯一的key
            'key'=>'api',
        ]
    ],

    // （必须）指定通用注释定义的文件地址
    'definitions'        => "app\common\controller\Definitions",
    // （必须）自动生成url规则，当接口不添加@Apidoc\Url ("xxx")注解时，使用以下规则自动生成
    'auto_url' => [
        // 字母规则，lcfirst=首字母小写；ucfirst=首字母大写；
        'letter_rule' => "lcfirst",
        // url前缀
        'prefix'=>"",
    ],
    // 是否自动注册路由
    'auto_register_routes'=>false,
    // （必须）缓存配置
    'cache'              => [
        // 是否开启缓存
        'enable' => false,
    ],
    // （必须）权限认证配置
    'auth'               => [
        // 是否启用密码验证(开启后分享/缓存/生成器等管理接口才可用)
        'enable'     => false,
        // 全局访问密码(启用认证前必须改掉示例默认值)
        'password'   => "123456",
        // token HMAC 签名密钥(启用认证前必须改成随机值)
        'secret_key' => "apidoc#erik.xyz",
        // 授权访问后的有效期
        'expire' => 24*60*60,
        // 同一 IP 每分钟登录尝试上限,0 表示关闭
        'login_rate_limit' => 20,
        // 明文密码登录必须走 HTTPS(本机回环地址除外)
        'require_https' => true,
        // 反向代理终止 TLS 时,信任 X-Forwarded-Proto 判断 HTTPS
        'trust_proxy' => false
    ],
    // 全局参数
    'params'=>[
        // （选配）全局的请求Header
        'header'=>[
            // name=字段名，type=字段类型，require=是否必须，default=默认值，desc=字段描述
            ['name'=>'Authorization','type'=>'string','require'=>true,'desc'=>'身份令牌Token'],
        ],
        // （选配）全局的请求Query
        'query'=>[
            // 同上 header
        ],
        // （选配）全局的请求Body
        'body'=>[
            // 同上 header
        ],
    ],
    // 全局响应体
    'responses'=>[
        // 成功响应体
        'success'=>[
            ['name'=>'code','desc'=>'业务代码','type'=>'int','require'=>1],
            ['name'=>'message','desc'=>'业务信息','type'=>'string','require'=>1],
            //参数同上 headers；main=true来指定接口Returned参数挂载节点
            ['name'=>'data','desc'=>'业务数据','main'=>true,'type'=>'object','require'=>1],
        ],
        // 异常响应体
        'error'=>[
            ['name'=>'code','desc'=>'业务代码','type'=>'int','require'=>1,'md'=>'/docs/HttpError.md'],
            ['name'=>'message','desc'=>'业务信息','type'=>'string','require'=>1],
        ]
    ],
    // （选配）全局响应状态码
    'responses_status'=>[
        [
            'name'=>'200',
            'desc'=>'请求成功'
        ],
        [
            'name'=>'401',
            'desc'=>'登录令牌无效',
            'contentType'=>''
        ],
    ],
    // （选配）apidoc路由前缀,默认apidoc
    'route_prefix'=>'/apidoc',
    //（选配）默认作者
    'default_author'=>'',
    //（选配）默认请求类型
    'default_method'=>'GET',
    //（选配）允许跨域访问
    'allowCrossDomain'=>false,
    //（选配）跨域 Origin 白名单（数组）。留空/不配置=保持原行为：回显请求的 Origin；
    // 配置后仅当请求 Origin 命中白名单才下发 CORS 头，未命中则不下发任何 CORS 头
    // 例：['https://admin.example.com', 'https://doc.example.com']
    'cors_origins'=>[],

    // （选配）解析时忽略的方法
    'ignored_methods'=>[],

    // （选配）数据库配置
    'database'=>[],
    // （选配）Markdown文档
    'docs'              => [],
    // （选配）代码生成器配置 注意：是一个二维数组
    'generator' =>[],
    // （选配）UIC-1 声明式生成器:只渲染模板到内存,不执行中间件、不写文件、不建表
    'ui_generator' => [],
    // （选配）代码模板
    'code_template'=>[],
    // （选配）接口分享功能
    'share'=>[
        // 是否开启接口分享功能
        'enable'=>false,
        // 自定义接口分享操作，二维数组，每个配置为一个按钮操作
        'actions'=>[]
    ],
    // （选配）协议定义解析与调试中继
    'protocols'=>[
        // 定义文件允许的根目录; 空数组表示仅允许 APIDOC_ROOT_PATH
        'allowed_roots'=>[],
        // 单个定义文件大小上限(字节)
        'max_file_bytes'=>2*1024*1024,
        // $ref/import 递归深度上限
        'max_depth'=>32,
        // 单个定义文件行数上限
        'max_lines'=>50000,
        // 单个定义最多允许的 import 数
        'max_imports'=>64,
        'debug'=>[
            // 是否允许服务端中继调试请求
            'relay_enable'=>false,
            // 中继接口是否要求 token/shareKey(缺失时按 true 处理)
            'relay_require_auth'=>true,
            // 每个 token/shareKey 每分钟请求上限
            'rate_limit_per_minute'=>60,
            // 单次调试超时上限(秒)
            'max_timeout'=>30,
            // 单次调试请求/响应字节上限(1MB)
            'max_bytes'=>1048576,
            // 每个 token/shareKey 同时存活的流式会话上限
            'max_sessions'=>4,
            // SSRF 守卫:默认拒绝回环/私网/链路本地/CGNAT,云元数据地址始终拒绝
            'allow_private_networks'=>false,
            // 主机白名单,空数组表示不限制;支持 api.example.com / *.example.com
            'allow_hosts'=>[],
            // unix socket 目标默认关闭
            'allow_unix_sockets'=>false,
            // 单次默认超时 5s、流式 session TTL 60s 是代码常量,不做配置项
        ],
    ],
];
