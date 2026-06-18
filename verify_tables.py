#!/usr/bin/env python3
"""验证 4 张表的结构和数据"""

import asyncio
import os
import sys

import asyncpg

# ===== 配置（从环境变量读取，避免密码硬编码提交到 git）=====
DB_HOST = os.getenv("DB_HOST", "16.162.33.130")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_USER = os.getenv("DB_USER", "alaya_user")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "genb")
DB_SCHEMA = os.getenv("DB_SCHEMA", "bank_agent_db")

if not DB_PASSWORD:
    print("❌ 请先设置环境变量 DB_PASSWORD")
    sys.exit(1)

EXPECTED_TABLES = ["tasks", "task_executions", "human_reviews", "feedback_samples"]


async def main():
    conn = await asyncpg.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASSWORD,
        database=DB_NAME
    )

    # 设置 search_path
    await conn.execute(f'SET search_path TO "{DB_SCHEMA}"')

    print("=" * 70)
    print(f"📊 Schema '{DB_SCHEMA}' 中的 4 张 C01 表结构")
    print("=" * 70)

    for table in EXPECTED_TABLES:
        print(f"\n📋 {table}")
        print("-" * 70)

        # 字段信息
        cols = await conn.fetch("""
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = $1 AND table_name = $2
            ORDER BY ordinal_position
        """, DB_SCHEMA, table)

        for col in cols:
            nullable = "NULL" if col["is_nullable"] == "YES" else "NOT NULL"
            default = f" DEFAULT {col['column_default']}" if col["column_default"] else ""
            print(f"   {col['column_name']:25s} {col['data_type']:30s} {nullable}{default}")

        # 索引信息
        indexes = await conn.fetch("""
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = $1 AND tablename = $2
            AND indexname NOT LIKE '%_pkey'
        """, DB_SCHEMA, table)

        if indexes:
            print(f"\n   📇 索引:")
            for idx in indexes:
                print(f"      {idx['indexname']:30s} {idx['indexdef']}")

        # 外键信息
        fks = await conn.fetch("""
            SELECT
                tc.constraint_name,
                kcu.column_name,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
                AND tc.table_schema = $1
                AND tc.table_name = $2
        """, DB_SCHEMA, table)

        if fks:
            print(f"\n   🔗 外键:")
            for fk in fks:
                print(f"      {fk['column_name']} -> {fk['foreign_table_name']}.{fk['foreign_column_name']}")

        # 数据行数
        count = await conn.fetchval(f'SELECT COUNT(*) FROM "{DB_SCHEMA}"."{table}"')
        print(f"\n   📊 当前数据行数: {count}")

    await conn.close()
    print("\n" + "=" * 70)
    print("✅ 验证完成")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())