# 清空数据库并重新做 Alembic 迁移的流程

## 方式一：保留现有 Alembic 配置，只清库 + 生成一次「初始化」迁移（推荐）

适合：已经有一个配置好的 `alembic/env.py`（异步、读 app 的 config 和 models），只想把库清掉，按当前模型重新建表。

### 1. 清空数据库

任选一种，让目标库变成「空库」（没有任何表，或整个库删掉再建）。

**PostgreSQL 示例：**

```bash
# 用 psql 连上 postgres（或你的 DB 主机）
psql -U postgres -h localhost

# 删库（会丢该库下所有数据）
DROP DATABASE IF EXISTS zerde_bot;

# 新建同名空库
CREATE DATABASE zerde_bot;
\q
```

或用你本地实际库名/用户，例如：

```bash
psql -U user -h localhost -d postgres -c "DROP DATABASE IF EXISTS zerde;"
psql -U user -h localhost -d postgres -c "CREATE DATABASE zerde;"
```

确保 `.env` 里的 `DATABASE_URL` 指向这个库（例如 `postgresql+asyncpg://user:password@localhost:5432/zerde`）。

### 2. 删除旧迁移文件（可选）

若你之前已有 `alembic/versions/*.py`，想「从零开始」只保留一个初始化迁移，可先删掉旧版本再生成新的：

```bash
rm -f alembic/versions/*.py
```

当前你项目里 `versions` 已是空的，可跳过。

### 3. 按「当前模型」生成一次初始化迁移

在项目根目录执行：

```bash
uv run alembic revision --autogenerate -m "initial"
```

会在 `alembic/versions/` 下生成一个 `xxxx_initial.py`，里面是创建所有表（chat_stats、vote_sessions、news_* 等）的 `upgrade()`。

### 4. 检查并执行迁移

- 打开 `alembic/versions/xxxx_initial.py`，确认表、列、类型是否符合预期。
- 执行：

```bash
uv run alembic upgrade head
```

之后库中会只有这一条迁移链，且所有表都由这一条初始化迁移创建。

---

## 方式二：完全重做 `alembic init`（从零初始化 Alembic）

适合：想连 Alembic 目录和配置都重来一遍。

### 1. 备份并删除现有 Alembic

```bash
# 备份当前 env.py（里面有 async、get_settings、model 的 import）
cp alembic/env.py /tmp/alembic_env_backup.py

# 删掉 alembic 目录和配置
rm -rf alembic
rm -f alembic.ini
```

### 2. 重新 init

```bash
uv run alembic init alembic
```

会重新生成 `alembic/` 和 `alembic.ini`。

### 3. 恢复 env 配置

- 用备份的 `env.py` 覆盖 `alembic/env.py`，或把原来 async + `get_settings()` + `Base.metadata` + 所有 model import 的逻辑再写回去。
- 确保 `env.py` 里：
  - 用 `get_settings().database_url` 作为连接 URL（不要用 `alembic.ini` 里的 `sqlalchemy.url` 作为运行时 URL）。
  - `target_metadata = Base.metadata`，且所有用到的 model 都在 env 里 import 过。

### 4. 清空数据库

同方式一第 1 步（DROP/CREATE DATABASE 或删光表）。

### 5. 生成并执行初始迁移

```bash
uv run alembic revision --autogenerate -m "initial"
uv run alembic upgrade head
```

---

## 小结

| 步骤 | 方式一（推荐） | 方式二（完全重做 init） |
|------|----------------|--------------------------|
| 清库 | DROP/CREATE DATABASE | 同左 |
| Alembic 目录 | 保留，只删 versions 里旧文件 | 删掉 alembic + alembic.ini 再 `alembic init` |
| env.py | 不动 | 用备份或重写 async + config + models |
| 生成迁移 | `alembic revision --autogenerate -m "initial"` | 同左 |
| 执行 | `alembic upgrade head` | 同左 |

你当前没有旧迁移文件，直接做「方式一」的 1 → 3 → 4」即可：清库 → `revision --autogenerate -m "initial"` → 检查并 `upgrade head`。
