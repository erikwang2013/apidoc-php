<?php
declare(strict_types=1);

/**
 * 冒烟测试（无框架、无依赖）: php tests/smoke.php
 * 覆盖: treeToList 深层 parent、缓存键清洗/目录对齐、原子写回环、分享列表解析、Auth 基础校验
 */

use erikwang2013\apidoc\Auth;
use erikwang2013\apidoc\generator\ParseTemplate;
use erikwang2013\apidoc\utils\ApiCrossDomain;
use erikwang2013\apidoc\utils\ApiShare;
use erikwang2013\apidoc\utils\Cache;
use erikwang2013\apidoc\utils\ConfigProvider;
use erikwang2013\apidoc\utils\DirAndFile;
use erikwang2013\apidoc\utils\Helper;
use erikwang2013\apidoc\utils\Request;

error_reporting(E_ALL);
$root = dirname(__DIR__);
define('APIDOC_ROOT_PATH', $root . '/');
// 与框架约定一致: 存储路径以 / 结尾(如 ThinkPHP runtimePath)
define('APIDOC_STORAGE_PATH', sys_get_temp_dir() . '/apidoc-smoke-' . getmypid() . '/');
@mkdir(APIDOC_STORAGE_PATH, 0755, true);

spl_autoload_register(function ($class) use ($root) {
    $prefix = 'erikwang2013\\apidoc\\';
    if (strpos($class, $prefix) === 0) {
        $file = $root . '/src/' . str_replace('\\', '/', substr($class, strlen($prefix))) . '.php';
        if (is_file($file)) {
            require $file;
        }
    }
});

$pass = 0;
$fail = 0;
function check(string $name, bool $cond): void
{
    global $pass, $fail;
    if ($cond) {
        $pass++;
        echo "PASS  {$name}\n";
    } else {
        $fail++;
        echo "FAIL  {$name}\n";
    }
}

class SmokePrefixProvider
{
    use \erikwang2013\apidoc\providers\BaseService;

    public static $config = [];

    public static function getApidocConfig() { return self::$config; }
    public static function databaseQuery($sql) { return []; }
    public static function getRootPath() { return APIDOC_ROOT_PATH; }
    public static function getRuntimePath() { return APIDOC_STORAGE_PATH; }
    public static function setLang($locale) {}
    public static function getLang($lang) { return $lang; }
    public static function handleResponseJson($res) { return $res; }
    public static function getTablePrefix() { return 'fw_'; }
}

// ---------- 1. treeToList: 每层 parent = 直接父级 ----------
$tree = [['id' => 1, 'children' => [['id' => 2, 'children' => [['id' => 3]]]]]];
$map = [];
foreach (Helper::treeToList($tree) as $n) {
    if (isset($n['id'])) {
        $map[$n['id']] = $n['parent'] ?? null;
    }
}
check('treeToList: 3层树 id=2 的 parent=1', ($map[2] ?? null) === 1);
check('treeToList: 3层树 id=3 的 parent=2(修复前会错成 1)', ($map[3] ?? null) === 2);

$tree2 = [['key' => 'a', 'children' => [['key' => 'b', 'children' => [['key' => 'c']]]]]];
$map2 = [];
foreach (Helper::treeToList($tree2, 'children', 'key') as $n) {
    if (isset($n['key'])) {
        $map2[$n['key']] = $n['parent'] ?? null;
    }
}
check('treeToList(自定义key): b.parent=a', ($map2['b'] ?? null) === 'a');
check('treeToList(自定义key): c.parent=b(修复前递归丢参会错)', ($map2['c'] ?? null) === 'b');

// ---------- 2. 缓存键: 保留子目录 + 防穿越 ----------
$cache = new Cache();
$k1 = $cache->getCacheKey('share/apiShare_abc');
check('缓存键保留子目录 share/', strpos($k1, '/share/apiShare_abc_') !== false);
check('缓存键默认目录为 apidoc/', strpos($k1, APIDOC_STORAGE_PATH . '/apidoc/') === 0);
$k2 = $cache->getCacheKey('../../etc/passwd');
check('缓存键防路径穿越(无 .. 段)', strpos($k2, '..') === false);
$keyA = $cache->getCacheKey('apis/apiDetail_v2_api_.._ClassA@methodA');
$keyB = $cache->getCacheKey('apis/apiDetail_v2_other_.._ClassB@methodB');
check('缓存键含 .. 不碰撞且无 ..', $keyA !== $keyB && strpos($keyA, '..') === false && strpos($keyB, '..') === false);
$cache->set('apis/apiDetail_v2_api_.._ClassA@methodA', 'A');
$cache->set('apis/apiDetail_v2_other_.._ClassB@methodB', 'B');
check(
    '缓存键含 .. 读写互不覆盖',
    $cache->get('apis/apiDetail_v2_api_.._ClassA@methodA') === 'A'
    && $cache->get('apis/apiDetail_v2_other_.._ClassB@methodB') === 'B'
);
$cache->delete('apis/apiDetail_v2_api_.._ClassA@methodA');
$cache->delete('apis/apiDetail_v2_other_.._ClassB@methodB');
check('cache withLock 回调返回值', $cache->withLock('smoke-lock', function () { return 42; }) === 42);

// ---------- 3. 缓存读写回环 + 原子写 + 落盘位置 ----------
$cache->set('share/apiShare_smoke', ['name' => 't', 'type' => 'api']);
$read = $cache->get('share/apiShare_smoke');
check('缓存 set/get 回环', ($read['name'] ?? null) === 't');
check('分享缓存落在 share/ 子目录', count((array)glob(APIDOC_STORAGE_PATH . '/apidoc/share/apiShare_smoke_*.php')) === 1);
check('写入无 .tmp 残留', count((array)glob(APIDOC_STORAGE_PATH . '/apidoc/share/*.tmp')) === 0);
$cache->delete('share/apiShare_smoke');
check('缓存 delete 后不可见', $cache->get('share/apiShare_smoke') === null || $cache->get('share/apiShare_smoke') === false);

// ---------- 4. 缓存目录与 cache.folder 对齐 ----------
ConfigProvider::set(['cache' => ['folder' => 'smokefolder']]);
$cache2 = new Cache();
check('缓存目录跟随 cache.folder(修复前写死 apidoc)', strpos($cache2->getCacheKey('x'), '/smokefolder/') !== false);
ConfigProvider::set(['cache' => ['folder' => 'apidoc']]);

// ---------- 5. 分享列表解析(修复: 键拍平导致列表恒空) ----------
$apiShare = new ApiShare();
$apiShare->addApiShare(['name' => '冒烟分享', 'type' => 'api', 'apiKeys' => ['k1']]);
$list = $apiShare->getSharePageList(['cache' => ['folder' => 'apidoc']], 1, 5);
check('分享列表可见(修复前恒为空)', ($list['total'] ?? 0) >= 1);
$listBadArray = $apiShare->getSharePageList(['cache' => ['folder' => 'apidoc']], ['bad'], 5);
$listBadStr = $apiShare->getSharePageList(['cache' => ['folder' => 'apidoc']], 'abc', 5);
check('分享列表: 非法 pageIndex 回退首页而非 TypeError', ($listBadArray['data'] ?? []) !== []
    && ($listBadStr['data'] ?? []) !== []);

// ---------- 6. Auth: 配置校验 + token 回环 ----------
$throwOk = false;
try {
    new Auth(['auth' => ['enable' => true, 'secret_key' => 's']]);
} catch (\Throwable $e) {
    $throwOk = true;
}
check('auth.enable=true 且无 password 时抛异常(修复前 md5(null) TypeError)', $throwOk);

$auth = new Auth(['auth' => ['enable' => true, 'password' => 'pw', 'secret_key' => 's', 'expire' => 3600]]);
$token = $auth->createToken('pw', 3600);
check('token 回环校验', $auth->checkToken($token, 'pw') === true);

// ---------- 7. 路径校验(防穿越) ----------
$realRoot = realpath(APIDOC_ROOT_PATH);
check('resolvePath: 合法相对路径放行', DirAndFile::resolvePathWithinRoot('src/Controller.php', APIDOC_ROOT_PATH) === $realRoot . '/src/Controller.php');
check('resolvePath: 开头斜杠的相对路径放行', DirAndFile::resolvePathWithinRoot('/src/Controller.php', APIDOC_ROOT_PATH) === $realRoot . '/src/Controller.php');
check('resolvePath: ../../ 穿越被拒', DirAndFile::resolvePathWithinRoot('../../etc/passwd', APIDOC_ROOT_PATH) === false);
check('resolvePath: NUL 字节被拒', DirAndFile::resolvePathWithinRoot("a\0b", APIDOC_ROOT_PATH) === false);
check('resolvePath: 非字符串被拒', DirAndFile::resolvePathWithinRoot(['x'], APIDOC_ROOT_PATH) === false);

// ---------- 7b. CORS: 无白名单不回显凭证,白名单才下发 ----------
$cors = ApiCrossDomain::corsHeaders(['allowCrossDomain' => true], 'https://evil.example');
check('CORS: 未配置白名单不下发 Allow-Credentials', !isset($cors['Access-Control-Allow-Credentials']));
$cors = ApiCrossDomain::corsHeaders(['allowCrossDomain' => true, 'cors_origins' => ['https://ok.example']], 'https://evil.example');
check('CORS: 未命中白名单不下发任何头', $cors === []);
$cors = ApiCrossDomain::corsHeaders(['allowCrossDomain' => true, 'cors_origins' => ['https://ok.example']], 'https://ok.example');
check('CORS: 白名单命中才下发凭证', ($cors['Access-Control-Allow-Credentials'] ?? '') === 'true');

// ---------- 7c. Auth: 默认凭据拒绝、HMAC token、登录限流 ----------
$rejected = false;
try {
    new Auth(['auth' => ['enable' => true, 'password' => '123456', 'secret_key' => 'random-secret']]);
} catch (\Throwable $e) {
    $rejected = true;
}
check('auth: 默认密码被拒绝', $rejected);
$rejected = false;
try {
    new Auth(['auth' => ['enable' => true, 'password' => 'pw', 'secret_key' => 'apidoc#erik.xyz']]);
} catch (\Throwable $e) {
    $rejected = true;
}
check('auth: 默认 secret_key 被拒绝', $rejected);

$authSec = new Auth(['auth' => ['enable' => true, 'password' => 'pw', 'secret_key' => 'random-secret', 'expire' => 3600]]);
$token = $authSec->createToken('pw');
check('token: HMAC 回环校验', $authSec->checkToken($token, 'pw') === true);
$tampered = substr($token, 0, -1) . (substr($token, -1) === 'a' ? 'b' : 'a');
check('token: 签名篡改被拒', $authSec->checkToken($tampered, 'pw') === false);
check('token: 口令不匹配被拒', $authSec->checkToken($token, 'other') === false);

$limited = new Auth(['auth' => ['enable' => true, 'password' => 'pw', 'secret_key' => 'random-secret', 'login_rate_limit' => 2]]);
$messages = [];
for ($i = 0; $i < 3; $i++) {
    try {
        $limited->verifyPlain('bad');
    } catch (\Throwable $e) {
        $messages[] = $e->getMessage();
    }
}
check('login: 超过限流上限被拒', strpos((string)end($messages), 'too many login attempts') !== false);
$limited->clearLoginFailures();
$loginOk = true;
try {
    $limited->verifyPlain('pw');
} catch (\Throwable $e) {
    $loginOk = false;
}
check('login: 成功后清除限流桶', $loginOk);

$incCache = new Cache();
$incKey = 'smoke/inc/' . getmypid();
$incCache->delete($incKey);
check('cache: increment 原子自增', $incCache->increment($incKey) === 1 && $incCache->increment($incKey) === 2);
$incCache->delete($incKey);
$incExpireCache = new Cache(['expire' => 120]);
$incExpireKey = 'smoke/inc-expire/' . getmypid();
$incExpireCache->delete($incExpireKey);
$incExpireCache->increment($incExpireKey);
$incRaw = (string)@file_get_contents($incExpireCache->getCacheKey($incExpireKey));
check('cache: increment 默认使用缓存有效期(修复前永久)', substr($incRaw, 8, 12) === '000000000120');
$incExpireCache->delete($incExpireKey);
$incExplicitKey = 'smoke/inc-expire-explicit/' . getmypid();
$incExpireCache->increment($incExplicitKey, 1, 60);
$incRaw = (string)@file_get_contents($incExpireCache->getCacheKey($incExplicitKey));
check('cache: increment 显式有效期生效', substr($incRaw, 8, 12) === '000000000060');
$incExpireCache->delete($incExplicitKey);

// ---------- 7d. Request: 非 JSON/空 body 归一为空数组 ----------
$_SERVER['REQUEST_METHOD'] = 'POST';
$_GET = [];
check('request: POST 非法/空 body 的 param 仍是数组', (new Request())->param() === []);
$_SERVER['REQUEST_METHOD'] = 'GET';

// ---------- 7e. provider initConfig 保留 database.prefix / handleArrayParams 缺键 ----------
ConfigProvider::set(['cache' => ['folder' => 'apidoc']]);
SmokePrefixProvider::$config = ['apps' => [], 'database' => ['prefix' => 'biz_']];
(new SmokePrefixProvider())->initConfig();
check(
    'provider initConfig 保留配置的 database.prefix',
    Helper::getObjectFindByField(ConfigProvider::get(), 'database.prefix') === 'biz_'
);
ConfigProvider::set(['cache' => ['folder' => 'apidoc']]);
$missingKeyWarnings = [];
set_error_handler(function (int $severity, string $message) use (&$missingKeyWarnings): bool {
    $missingKeyWarnings[] = $message;
    return true;
});
try {
    $parsedItems = Helper::handleArrayParams([['name' => 'code']], 'desc', ['lang_get_function' => null]);
} finally {
    restore_error_handler();
}
check(
    'handleArrayParams 允许配置项缺少 desc',
    ($parsedItems[0]['desc'] ?? null) === '' && $missingKeyWarnings === []
);

// ---------- 8. 模板条件求值器(无 eval) 端到端 ----------
$pwn = sys_get_temp_dir() . '/apidoc-smoke-pwned';
@unlink($pwn);
$tplFile = APIDOC_STORAGE_PATH . 'cond.tpl';
file_put_contents($tplFile, implode("\n", [
    'T:{if 1 == 1}YES{/if}',
    'F:{if 1 == 2}NO{/if}',
    'A:{if 1 == 1 && 2 >= 2}AND{/if}',
    'O:{if 1 == 2 || 3 == 3}OR{/if}',
    'X:{if system(\'touch ' . $pwn . '\')}PWNED{/if}',
    'R:{if a =~ b}REGEX{/if}',
]));
$out = (new ParseTemplate())->compile($tplFile, []);
check('if 条件: 真值成立', strpos($out, 'T:YES') !== false);
check('if 条件: 假值不输出', strpos($out, 'F:NO') === false);
check('if 条件: && 复合成立', strpos($out, 'A:AND') !== false);
check('if 条件: || 复合成立', strpos($out, 'O:OR') !== false);
check('if 条件: 恶意载荷不执行', strpos($out, 'PWNED') === false && !file_exists($pwn));
check('if 条件: 无法解析表达式按假', strpos($out, 'REGEX') === false);

echo "\n{$pass} passed, {$fail} failed\n";
exit($fail > 0 ? 1 : 0);
