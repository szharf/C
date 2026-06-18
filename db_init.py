#!/usr/bin/env python3
"""
数据库初始化脚本：
1. 测试连接
2. 创建 schema（bank_agent_db）
3. 创建表（tasks, task_executions, human_reviews, feedback_samples）
"""

import asyncio
import os
import sys
from urllib.parse import quote_plus

import asyncpg
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

# ===== 配置（从环境变量读取，避免密码硬编码提交到 git）=====
DB_HOST = os.getenv("DB_HOST", "16.162.33.130")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_USER = os.getenv("DB_USER", "alaya_user")
DB_PASSWORD = os.getenv("DB_PASSWORD")  # 必须通过环境变量传入
DB_NAME = os.getenv("DB_NAME", "genb")
DB_SCHEMA = os.getenv("DB_SCHEMA", "bank_agent_db")

if not DB_PASSWORD:
    print("❌ 请先设置环境变量 DB_PASSWORD（不要硬编码到脚本中）")
    print("   Windows:  $env:DB_PASSWORD='your_password'")
    print("   Linux:    export DB_PASSWORD='your_password'")
    sys.exit(1)

# asyncpg DSN（无 schema）
ADMIN_DSN = f"postgresql://{DB_USER}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# SQLAlchemy async DSN（带 schema 选项）
SA_DSN = f"postgresql+asyncpg://{DB_USER}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"


async def test_connection():
    """测试连接并打印版本"""
    print("=" * 60)
    print(f"1) 测试连接到 {DB_HOST}:{DB_PORT}/{DB_NAME}...")
    print("=" * 60)
    try:
        conn = await asyncpg.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASSWORD,
            database=DB_NAME, timeout=10
        )
        ver = await conn.fetchval("SELECT version()")
        print(f"✅ 连接成功")
        print(f"   {ver}")

        # 列出所有 schema
        rows = await conn.fetch(
            "SELECT schema_name FROM information_schema.schemata "
            "WHERE schema_name NOT LIKE 'pg_%' "
            "AND schema_name <> 'information_schema'"
        )
        schemas = [r["schema_name"] for r in rows]
        print(f"   现有 schemas: {schemas}")

        await conn.close()
        return True
    except Exception as e:
        print(f"❌ 连接失败: {type(e).__name__}: {e}")
        return False


async def create_schema():
    """创建 schema"""
    print("\n" + "=" * 60)
    print(f"2) 创建 schema '{DB_SCHEMA}'...")
    print("=" * 60)
    try:
        conn = await asyncpg.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASSWORD,
            database=DB_NAME
        )
        exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name = $1)",
            DB_SCHEMA
        )
        if exists:
            print(f"ℹ️  schema '{DB_SCHEMA}' 已存在")
        else:
            await conn.execute(f'CREATE SCHEMA "{DB_SCHEMA}"')
            print(f"✅ schema '{DB_SCHEMA}' 创建成功")

        # 验证
        rows = await conn.fetch(
            "SELECT schema_name FROM information_schema.schemata WHERE schema_name = $1",
            DB_SCHEMA
        )
        print(f"   验证: {[r['schema_name'] for r in rows]}")

        await conn.close()
        return True
    except Exception as e:
        print(f"❌ 创建 schema 失败: {type(e).__name__}: {e}")
        return False


async def create_tables():
    """通过 SQLAlchemy ORM 创建表"""
    print("\n" + "=" * 60)
    print(f"3) 通过 SQLAlchemy ORM 在 '{DB_SCHEMA}' 中创建表...")
    print("=" * 60)

    # 临时设置 search_path，让 SQLAlchemy 在指定 schema 建表
    import os
    os.environ["DB_SCHEMA"] = DB_SCHEMA

    try:
        # 创建带 schema 搜索路径的引擎
        engine = create_async_engine(
            SA_DSN,
            echo=False,
            connect_args={"server_settings": {"search_path": f"{DB_SCHEMA},public"}}
        )

        # 导入项目模型（必须在 engine 创建后导入，确保 Base 已注册）
        from app.database import Base
        import app.models.task  # noqa: F401
        import app.models.execution  # noqa: F401
        import app.models.review  # noqa: F401
        import app.models.feedback  # noqa: F401

        # 显示要创建的表
        tables = list(Base.metadata.tables.keys())
        print(f"   待创建表: {tables}")

        # 在指定 schema 中建表
        async with engine.begin() as conn:
            await conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{DB_SCHEMA}"'))
            # 强制表创建到指定 schema
            await conn.run_sync(Base.metadata.create_all, checkfirst=True)

        print("✅ 表创建/验证成功")

        # 列出表
        async with engine.connect() as conn:
            result = await conn.execute(text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = :schema ORDER BY table_name"
            ), {"schema": DB_SCHEMA})
            tables = [row[0] for row in result]
            print(f"   '{DB_SCHEMA}' 中的表: {tables}")

        await engine.dispose()
        return True
    except Exception as e:
        print(f"❌ 创建表失败: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return False


async def verify_tables():
    """验证表结构"""
    print("\n" + "=" * 60)
    print(f"4) 验证表结构...")
    print("=" * 60)
    try:
        conn = await asyncpg.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASSWORD,
            database=DB_NAME
        )
        rows = await conn.fetch(
            "SELECT table_name, column_name, data_type, is_nullable "
            "FROM information_schema.columns "
            "WHERE table_schema = $1 "
            "ORDER BY table_name, ordinal_position",
            DB_SCHEMA
        )

        current_table = None
        for row in rows:
            if row["table_name"] != current_table:
                current_table = row["table_name"]
                print(f"\n   📋 {current_table}")
            nullable = "NULL" if row["is_nullable"] == "YES" else "NOT NULL"
            print(f"      - {row['column_name']:25s} {row['data_type']:30s} {nullable}")

        await conn.close()
        return True
    except Exception as e:
        print(f"❌ 验证失败: {type(e).__name__}: {e}")
        return False


async def main():
    """主流程"""
    print("\n" + "🚀 C01 智能审单专家智能体 - 数据库初始化")
    print(f"   目标: {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
    print(f"   Schema: {DB_SCHEMA}\n")

    if not await test_connection():
        sys.exit(1)

    if not await create_schema():
        sys.exit(1)

    if not await create_tables():
        sys.exit(1)

    await verify_tables()

    print("\n" + "=" * 60)
    print("✅ 数据库初始化完成")
    print("=" * 60)
    print(f"\n📝 下一步：更新 .env 中的 DATABASE_URL：")
    print(f"   DATABASE_URL=postgresql+asyncpg://{DB_USER}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}?options=-csearch_path%3D{DB_SCHEMA}")
    print()


if __name__ == "__main__":
    asyncio.run(main())