"""人脸检测能力子包。

子模块 import 触发 @register 装饰器执行，把实现类登记到全局注册表。
新增实现时，在此追加 `from . import xxx_impl  # noqa: F401`。
"""

from . import insightface_impl  # noqa: F401
