"""
HTTP客户端工具 - 提供可扩展的网络请求功能
默认包含User-Agent: 'PostmanRuntime/7.49.1'头部
"""
import time
import logging
from typing import Dict, Any, Optional, Union, Callable
from functools import wraps
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# 设置日志
logger = logging.getLogger(__name__)


class HTTPClientError(Exception):
    """HTTP客户端异常基类"""
    pass


class RequestError(HTTPClientError):
    """请求错误"""
    pass


class MaxRetriesExceededError(HTTPClientError):
    """最大重试次数超出错误"""
    pass


class Middleware:
    """中间件基类"""
    
    def process_request(self, request_kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """处理请求参数"""
        return request_kwargs
    
    def process_response(self, response: requests.Response) -> requests.Response:
        """处理响应"""
        return response
    
    def process_exception(self, exception: Exception) -> Exception:
        """处理异常"""
        return exception


class AuthMiddleware(Middleware):
    """认证中间件"""
    
    def __init__(self, token: Optional[str] = None, auth_header: str = 'Authorization'):
        self.token = token
        self.auth_header = auth_header
    
    def process_request(self, request_kwargs: Dict[str, Any]) -> Dict[str, Any]:
        if self.token:
            headers = request_kwargs.get('headers', {})
            headers[self.auth_header] = f'Bearer {self.token}'
            request_kwargs['headers'] = headers
        return request_kwargs


class LoggingMiddleware(Middleware):
    """日志中间件"""
    
    def process_request(self, request_kwargs: Dict[str, Any]) -> Dict[str, Any]:
        method = request_kwargs.get('method', 'GET').upper()
        url = request_kwargs.get('url', '')
        logger.debug(f"准备发送请求: {method} {url}")
        return request_kwargs
    
    def process_response(self, response: requests.Response) -> requests.Response:
        logger.debug(f"收到响应: {response.status_code} {response.reason} - {response.url}")
        return response
    
    def process_exception(self, exception: Exception) -> Exception:
        logger.error(f"请求异常: {exception}")
        return exception


class CacheMiddleware(Middleware):
    """缓存中间件（简单内存缓存）"""
    
    def __init__(self, cache_ttl: int = 300):
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.cache_ttl = cache_ttl
    
    def _get_cache_key(self, method: str, url: str, params: Dict, data: Any) -> str:
        """生成缓存键"""
        import json
        key_parts = [method, url]
        if params:
            key_parts.append(json.dumps(params, sort_keys=True))
        if data:
            key_parts.append(json.dumps(data, sort_keys=True))
        return hash(''.join(str(p) for p in key_parts))
    
    def process_request(self, request_kwargs: Dict[str, Any]) -> Dict[str, Any]:
        # 检查缓存
        cache_key = self._get_cache_key(
            request_kwargs.get('method', 'GET'),
            request_kwargs.get('url', ''),
            request_kwargs.get('params', {}),
            request_kwargs.get('data', {}) or request_kwargs.get('json', {})
        )
        
        cache_entry = self.cache.get(cache_key)
        if cache_entry and time.time() - cache_entry['timestamp'] < self.cache_ttl:
            # 返回缓存的响应
            request_kwargs['_cache_hit'] = True
            request_kwargs['_cached_response'] = cache_entry['response']
        
        return request_kwargs
    
    def process_response(self, response: requests.Response) -> requests.Response:
        # 缓存GET请求的响应
        request_kwargs = getattr(response.request, '_request_kwargs', {})
        if request_kwargs.get('method', 'GET').upper() == 'GET' and response.status_code == 200:
            cache_key = self._get_cache_key(
                request_kwargs.get('method', 'GET'),
                request_kwargs.get('url', ''),
                request_kwargs.get('params', {}),
                request_kwargs.get('data', {}) or request_kwargs.get('json', {})
            )
            self.cache[cache_key] = {
                'response': response,
                'timestamp': time.time()
            }
        
        return response


class HTTPClient:
    """
    HTTP客户端 - 提供可扩展的网络请求功能
    
    特性：
    1. 默认User-Agent头部
    2. 自动重试机制
    3. 会话管理
    4. 中间件支持
    5. 请求限流
    6. 错误处理
    """
    
    def __init__(
        self,
        default_headers: Optional[Dict[str, str]] = None,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        retry_status_codes: Optional[list] = None,
        enable_rate_limit: bool = False,
        rate_limit_per_second: int = 10
    ):
        """
        初始化HTTP客户端
        
        Args:
            default_headers: 默认请求头
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            retry_status_codes: 需要重试的状态码列表
            enable_rate_limit: 是否启用请求限流
            rate_limit_per_second: 每秒请求限制
        """
        # 设置默认头部，包含User-Agent
        self.default_headers = default_headers or {}
        if 'User-Agent' not in self.default_headers:
            self.default_headers['User-Agent'] = 'PostmanRuntime/7.49.1'
        
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.retry_status_codes = retry_status_codes or [429, 500, 502, 503, 504]
        
        # 请求限流配置
        self.enable_rate_limit = enable_rate_limit
        self.rate_limit_per_second = rate_limit_per_second
        self.last_request_time = 0
        
        # 中间件列表
        self.middlewares: list[Middleware] = []
        
        # 添加默认中间件
        self.add_middleware(LoggingMiddleware())
        
        # 创建会话
        self.session = self._create_session()
    
    def _create_session(self) -> requests.Session:
        """创建配置好的requests会话"""
        session = requests.Session()
        
        # 配置重试策略
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=self.retry_delay,
            status_forcelist=self.retry_status_codes,
            allowed_methods=["GET", "POST", "PUT", "DELETE", "PATCH"]
        )
        
        # 创建适配器
        adapter = HTTPAdapter(max_retries=retry_strategy,pool_connections=400,pool_maxsize=400)
        
        # 挂载适配器
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # 设置默认头部
        session.headers.update(self.default_headers)
        
        return session
    
    def add_middleware(self, middleware: Middleware) -> None:
        """添加中间件"""
        self.middlewares.append(middleware)
    
    def _apply_middlewares_request(self, request_kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """应用请求中间件"""
        for middleware in self.middlewares:
            request_kwargs = middleware.process_request(request_kwargs)
        return request_kwargs
    
    def _apply_middlewares_response(self, response: requests.Response) -> requests.Response:
        """应用响应中间件"""
        for middleware in self.middlewares:
            response = middleware.process_response(response)
        return response
    
    def _apply_middlewares_exception(self, exception: Exception) -> Exception:
        """应用异常中间件"""
        for middleware in self.middlewares:
            exception = middleware.process_exception(exception)
        return exception
    
    def _rate_limit(self) -> None:
        """请求限流"""
        if not self.enable_rate_limit:
            return
        
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < 1.0 / self.rate_limit_per_second:
            sleep_time = (1.0 / self.rate_limit_per_second) - time_since_last_request
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
    
    def request(
        self,
        method: str,
        url: str,
        params: Optional[Dict] = None,
        data: Optional[Union[Dict, str, bytes]] = None,
        json: Optional[Dict] = None,
        headers: Optional[Dict] = None,
        **kwargs
    ) -> requests.Response:
        """
        发送HTTP请求
        """
        # 准备请求参数
        request_kwargs = {
            'method': method.upper(),
            'url': url,
            'params': params if params is not None else {},
            'data': data,
            'json': json,
            'headers': headers if headers is not None else {},
            'timeout': kwargs.pop('timeout', self.timeout),
            **kwargs
        }
        
        # 针对 longhuvip.com 系列域名的差异化处理
        if 'longhuvip.com' in url:
            # 1. 处理 apphis.longhuvip.com (历史数据 -> urlencoded)
            if 'apphis.longhuvip.com' in url:
                # 注入特殊 Header (GET 和 POST 都需要)
                request_kwargs['headers'].update({
                    'User-Agent': 'lhb/5.23.1 (com.kaipanla.www; build:1; iOS 16.3.1) Alamofire/4.9.1',
                    'Accept-Language': 'zh-Hans-CN;q=1.0',
                    'Accept': '*/*',
                })
                if request_kwargs['method'] == 'POST':
                    request_kwargs['headers']['Content-Type'] = 'application/x-www-form-urlencoded; charset=utf-8'
                    # 强制将 params 转移到 data (POST body)
                    if request_kwargs['params'] and not request_kwargs['data']:
                        request_kwargs['data'] = request_kwargs['params']
                        request_kwargs['params'] = {}
            
            # 2. 处理 apphwhq.longhuvip.com (实时行情 -> multipart/form-data)
            elif 'apphwhq.longhuvip.com' in url:
                if request_kwargs['method'] == 'POST':
                    p = request_kwargs.get('params') or request_kwargs.get('data') or {}
                    if isinstance(p, dict) and p:
                        # 在 requests 中，传递 files 参数会自动使用 multipart/form-data 格式
                        # 格式为 {key: (None, value)} 表示没有文件名的表单字段
                        request_kwargs['files'] = {k: (None, str(v)) for k, v in p.items()}
                        request_kwargs['data'] = None
                        request_kwargs['params'] = {}
                        # 注意：不要手动设置 Content-Type，让 requests 自动生成带 boundary 的 Header

        # 合并头部
        request_kwargs['headers'] = {**self.default_headers, **request_kwargs['headers']}
        
        # 应用请求中间件
        request_kwargs = self._apply_middlewares_request(request_kwargs)
        
        # 检查缓存
        if request_kwargs.get('_cache_hit', False):
            return request_kwargs['_cached_response']
        
        # 请求限流
        self._rate_limit()
        
        # 发送请求（带重试）
        last_exception = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.request(**request_kwargs)
                
                # 检查是否需要重试
                if response.status_code in self.retry_status_codes and attempt < self.max_retries:
                    logger.warning(f"请求失败，状态码: {response.status_code}，第{attempt + 1}次重试...")
                    time.sleep(self.retry_delay * (2 ** attempt))  # 指数退避
                    continue
                
                # 应用响应中间件
                response = self._apply_middlewares_response(response)
                
                # 保存请求参数到响应对象（用于缓存等）
                response.request._request_kwargs = request_kwargs
                
                # 检查响应状态
                response.raise_for_status()
                
                return response
                
            except requests.exceptions.RequestException as e:
                last_exception = e
                logger.warning(f"请求异常，第{attempt + 1}次尝试: {e}")
                
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay * (2 ** attempt))  # 指数退避
                else:
                    break
        
        # 所有重试都失败
        if last_exception:
            last_exception = self._apply_middlewares_exception(last_exception)
            raise MaxRetriesExceededError(f"请求失败，已达到最大重试次数({self.max_retries})") from last_exception
        else:
            raise RequestError("请求失败")
    
    def get(self, url: str, params: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送GET请求"""
        return self.request('GET', url, params=params, headers=headers, **kwargs)
    
    def post(self, url: str, data: Optional[Union[Dict, str, bytes]] = None, 
             json: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送POST请求"""
        return self.request('POST', url, data=data, json=json, headers=headers, **kwargs)
    
    def put(self, url: str, data: Optional[Union[Dict, str, bytes]] = None, 
            json: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送PUT请求"""
        return self.request('PUT', url, data=data, json=json, headers=headers, **kwargs)
    
    def delete(self, url: str, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送DELETE请求"""
        return self.request('DELETE', url, headers=headers, **kwargs)
    
    def patch(self, url: str, data: Optional[Union[Dict, str, bytes]] = None, 
              json: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送PATCH请求"""
        return self.request('PATCH', url, data=data, json=json, headers=headers, **kwargs)
    
    def head(self, url: str, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送HEAD请求"""
        return self.request('HEAD', url, headers=headers, **kwargs)
    
    def options(self, url: str, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
        """发送OPTIONS请求"""
        return self.request('OPTIONS', url, headers=headers, **kwargs)
    
    def close(self) -> None:
        """关闭会话"""
        self.session.close()
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()


# 创建默认客户端实例
default_client = HTTPClient(
    default_headers={'User-Agent': 'PostmanRuntime/7.49.1'},
    timeout=600,
    max_retries=3,
    retry_delay=1.0
)

# 快捷函数
def get(url: str, params: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
    """快捷GET请求"""
    return default_client.get(url, params=params, headers=headers, **kwargs)

def post(url: str, data: Optional[Union[Dict, str, bytes]] = None, 
         json: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
    """快捷POST请求"""
    return default_client.post(url, data=data, json=json, headers=headers, **kwargs)

def put(url: str, data: Optional[Union[Dict, str, bytes]] = None, 
        json: Optional[Dict] = None, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
    """快捷PUT请求"""
    return default_client.put(url, data=data, json=json, headers=headers, **kwargs)

def delete(url: str, headers: Optional[Dict] = None, **kwargs) -> requests.Response:
    """快捷DELETE请求"""
    return default_client.delete(url, headers=headers, **kwargs)

# 兼容性别名
http_client = default_client
