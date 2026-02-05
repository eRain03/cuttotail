#!/usr/bin/env python3
"""
密码迁移脚本
将所有用户密码重置为 123456（使用新的哈希方法）
"""

import json
import os
from auth import get_password_hash

# 配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, "users.json")
DEFAULT_PASSWORD = "123456"

def migrate_passwords():
    """迁移所有用户密码"""
    
    # 1. 检查文件是否存在
    if not os.path.exists(USERS_FILE):
        print(f"❌ 错误: {USERS_FILE} 不存在")
        return
    
    # 2. 读取现有用户
    with open(USERS_FILE, 'r', encoding='utf-8') as f:
        users = json.load(f)
    
    if not isinstance(users, list):
        print("❌ 错误: users.json 格式不正确")
        return
    
    print(f"📊 找到 {len(users)} 个用户")
    print(f"🔐 将所有密码重置为: {DEFAULT_PASSWORD}")
    print("-" * 50)
    
    # 3. 备份原文件
    backup_file = USERS_FILE + ".backup"
    with open(backup_file, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=4, ensure_ascii=False)
    print(f"✅ 已备份原文件到: {backup_file}")
    
    # 4. 重置所有密码
    new_password_hash = get_password_hash(DEFAULT_PASSWORD)
    updated_count = 0
    
    for user in users:
        if 'username' in user:
            user['password'] = new_password_hash
            updated_count += 1
            print(f"✅ 已重置用户: {user['username']} (角色: {user.get('role', 'user')})")
    
    # 5. 保存更新后的数据
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=4, ensure_ascii=False)
    
    print("-" * 50)
    print(f"🎉 迁移完成！")
    print(f"📝 更新了 {updated_count} 个用户")
    print(f"🔑 所有用户密码已重置为: {DEFAULT_PASSWORD}")
    print()
    print("⚠️  重要提示:")
    print("   1. 请重启后端服务")
    print("   2. 使用新密码 123456 登录")
    print("   3. 登录后建议用户修改密码")
    print()
    print(f"💾 原数据已备份至: {backup_file}")

if __name__ == "__main__":
    try:
        migrate_passwords()
    except Exception as e:
        print(f"❌ 迁移失败: {e}")
        import traceback
        traceback.print_exc()
