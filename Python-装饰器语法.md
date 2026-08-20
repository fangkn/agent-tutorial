---
title: "Python 装饰器语法"
tags:
  - python
  - beginner
  - syntax
aliases:
  - "Python Decorator"
  - "Python 装饰器"
status: pending
updated: 2026-08-20
---

# Python 装饰器语法

> [!note] 摘要
> 装饰器是一种“不修改原函数主体，就给函数或类增加额外行为”的语法机制。

## 学习要点

- 函数在 Python 中也是对象，可以被保存、传递和返回。
- `@decorator` 是装饰器语法，本质上是在定义完成后把原对象交给装饰器加工。
- 装饰器通常通过一个 `wrapper` 包住原函数，在调用前后增加日志、计时、鉴权或重试。
- `@dataclass(frozen=True)` 是“带配置调用装饰器”的例子：它把普通类加工成数据类，并设置为不可修改。
- 装饰器要使用 `functools.wraps` 保留原函数名称和文档，否则调试信息会变差。

## 1. 先理解：函数也是对象

在 Python 中，函数不只是“执行代码的入口”，它本身也是一个对象。可以把函数保存到变量里、作为参数传给另一个函数，也可以从函数中返回另一个函数。

```python
def greet(name: str) -> str:
    return f"你好，{name}"


another_greet = greet
print(another_greet("小明"))
```

`another_greet` 和 `greet` 指向同一个函数。装饰器正是利用了“函数可以被当作对象传递”这个特点。

## 2. 装饰器是什么

装饰器（Decorator）是一个接收函数或类、再返回一个新函数或新类的函数。

把它想成“给原函数包一层外壳”：原函数负责完成原来的工作，外壳负责增加额外工作。

```python
from collections.abc import Callable
from functools import wraps
from typing import Any


def log_call(func: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        # 先做额外工作，再调用原函数。
        print(f"开始调用：{func.__name__}")
        result = func(*args, **kwargs)

        # 必须返回原函数结果，否则调用方会得到 None。
        print(f"调用完成：{func.__name__}")
        return result

    return wrapper


@log_call
def add(a: int, b: int) -> int:
    return a + b


print(add(2, 3))
```

调用 `add(2, 3)` 时，实际上执行的是 `wrapper(2, 3)`：

1. `wrapper` 打印“开始调用”。
2. `wrapper` 调用原来的 `add`。
3. 打印“调用完成”。
4. 把原函数结果返回给调用方。

## 3. `@` 语法到底做了什么

下面两种写法等价：

```python
@log_call
def add(a: int, b: int) -> int:
    return a + b
```

```python
def add(a: int, b: int) -> int:
    return a + b


# 函数定义完成后，用装饰器替换原函数。
add = log_call(add)
```

所以，`@log_call` 不是在调用函数 `add`，而是在定义完 `add` 后，用 `log_call` 把它替换成包装后的版本。

可以记成：

```text
@装饰器
def 原函数():
    ...

等价于：

原函数 = 装饰器(原函数)
```

## 4. `wrapper`、`*args` 和 `**kwargs`

装饰器通常不知道未来会装饰什么函数，所以包装函数要接收任意参数：

- `*args`：收集位置参数，例如 `add(2, 3)` 中的 `2` 和 `3`。
- `**kwargs`：收集关键字参数，例如 `greet(name="小明")` 中的 `name`。

下面是包装函数的简化片段；完整装饰器中，`func` 会由外层函数传入。

```python
def wrapper(*args: Any, **kwargs: Any) -> Any:
    # 把收集到的参数重新展开，传给原函数。
    return func(*args, **kwargs)
```

## 5. 为什么要使用 `functools.wraps`

如果不使用 `wraps`，原函数名称和文档可能会被包装函数覆盖：

```python
from functools import wraps


def log_call(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        print(f"调用：{func.__name__}")
        return func(*args, **kwargs)

    return wrapper
```

`@wraps(func)` 会保留原函数的 `__name__`、`__doc__` 等信息。只要自己写了 `wrapper`，通常就应该加上 `@wraps(func)`。

## 6. 带配置的装饰器

有时希望这样使用：

```python
@repeat(times=3)
def say_hello() -> None:
    print("你好")
```

它需要三层结构：

1. `repeat(times=3)` 接收装饰器配置。
2. `decorator(func)` 接收被装饰的函数。
3. `wrapper(*args, **kwargs)` 在真正调用时增加行为。

```python
from collections.abc import Callable
from functools import wraps
from typing import Any


def repeat(times: int) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result: Any = None
            for _ in range(times):
                result = func(*args, **kwargs)
            return result

        return wrapper

    return decorator


@repeat(times=3)
def say_hello() -> str:
    print("你好")
    return "done"


say_hello()
```

它大致等价于：

```python
say_hello = repeat(times=3)(say_hello)
```

注意：`repeat(times=3)` 先返回真正的装饰器，等函数定义完成后才接收 `say_hello`。

## 7. `@dataclass` 是什么关系

`dataclass` 也是装饰器，不过它装饰的是类，而不是函数：

```python
from dataclasses import dataclass


@dataclass
class User:
    name: str
    age: int


user = User(name="小明", age=18)
print(user)
```

它会根据类里的字段自动补充常见的数据保存代码，例如 `__init__` 和更易读的打印形式。`@dataclass` 大致可以理解为：

```python
class User:
    name: str
    age: int


User = dataclass(User)
```

### `@dataclass(frozen=True)`

```python
@dataclass(frozen=True)
class StreamEvent:
    type: str
    delta: str = ""
```

`frozen=True` 表示对象创建后不能修改：

```python
event = StreamEvent(type="text.delta", delta="你好")
event.delta = "改写"  # 会报错
```

带参数的装饰器可以理解为：

```text
@dataclass(frozen=True)

等价于：

类名 = dataclass(frozen=True)(类名)
```

流式事件一旦从上游收到，就代表已经发生的事实；使用不可修改的数据对象可以减少后续代码误改事件的风险。

## 8. 装饰器适合解决什么问题

装饰器适合集中处理多个函数都会用到的横切逻辑：

- 记录调用日志和耗时。
- 检查权限或登录状态。
- 统计调用次数和错误率。
- 对暂时性失败进行有限重试。
- 注册路由、命令或工具。
- 为类自动增加初始化、比较或序列化能力。

它不适合隐藏复杂业务规则。装饰器叠加太多时，读者很难看出一次调用经过了哪些步骤，此时应考虑显式的 service 或 pipeline。

## 9. 常见坑

- 忘记 `return result`，导致原函数有返回值，调用后却得到 `None`。
- 忘记 `@wraps(func)`，导致调试时看到的函数名称变成 `wrapper`。
- 在装饰器定义时就执行原函数，而不是在 `wrapper` 内执行。
- 多个装饰器叠加时忽略顺序：靠近函数的装饰器通常先作用。
- 在装饰器里捕获所有异常后静默忽略，导致真实错误被隐藏。
- 把权限、重试或副作用规则只放在装饰器里，调用方无法看出真实行为。
- 使用 `frozen=True` 后仍试图修改对象；需要新状态时应创建新对象。


## 10. 验收标准

- 能解释 `@log_call` 与 `func = log_call(func)` 的关系。
- 能写出一个接收 `*args`、`**kwargs` 并返回原函数结果的装饰器。
- 能说明 `@wraps(func)` 解决了什么问题。
- 能区分普通装饰器 `@decorator` 和带配置装饰器 `@decorator(option=value)`。
- 能解释 `@dataclass(frozen=True)` 为什么可以用于不可变的事件对象。
- 能指出装饰器中的异常、返回值、执行顺序和副作用边界。

## 参考资料

- [Python 官方文档：函数定义](https://docs.python.org/3/reference/compound_stmts.html#function-definitions)
- [Python 官方文档：类定义](https://docs.python.org/3/reference/compound_stmts.html#class-definitions)
- [Python 官方文档：functools.wraps](https://docs.python.org/3/library/functools.html#functools.wraps)
- [Python 官方文档：dataclasses](https://docs.python.org/3/library/dataclasses.html)
