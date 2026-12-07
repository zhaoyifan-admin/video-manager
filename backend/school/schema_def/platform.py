"""D19 平台治理域表定义（school 域自建部分）。

平台已存在且被三个子系统共享的表（users / sys_role / sys_user_role / sys_menu /
sys_dict_type / sys_dict_item / sys_config）直接复用，不在此重复定义。
本文件只声明 school 域需要新增的治理表。
"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    build_table(
        "sys_campus",
        "校区档案",
        "platform",
        """
        campus_code VARCHAR(64) NOT NULL '校区编码，同租户内唯一'
        campus_name VARCHAR(128) NOT NULL '校区名称'
        campus_short_name VARCHAR(64) NOT NULL DEFAULT '' '校区简称'
        campus_type VARCHAR(32) NOT NULL DEFAULT 'MAIN' 'MAIN 主校区 / BRANCH 分校区'
        address VARCHAR(255) NOT NULL DEFAULT '' '详细地址'
        contact_name VARCHAR(64) NOT NULL DEFAULT '' '联系人'
        contact_phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        area_code VARCHAR(32) NOT NULL DEFAULT '' '场地编码，一卡通场景前缀'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "campus_code"]],
    ),
    build_table(
        "sys_org",
        "学校组织架构",
        "platform",
        """
        org_code VARCHAR(64) NOT NULL '组织编码，同租户内唯一'
        org_name VARCHAR(128) NOT NULL '组织名称'
        org_type VARCHAR(32) NOT NULL 'COLLEGE 学院 / MAJOR 专业 / GRADE 年级 / CLASS 班级 / DEPT 行政部门 / GROUP 临时组'
        parent_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '父组织 ID，0 为根'
        ancestor_path VARCHAR(500) NOT NULL DEFAULT '' '祖级路径，形如 /1/12/35/'
        dept_id INT UNSIGNED NOT NULL DEFAULT 0 '对应平台 sys_dept.id，复用部门可见性'
        leader_user_id INT UNSIGNED NOT NULL DEFAULT 0 '负责人 user_id'
        stage_scope VARCHAR(64) NOT NULL DEFAULT '' '适用学段，逗号分隔，空为全学段'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        indexes=[Index("idx_org_parent", ["parent_id", "status"])],
        unique_keys=[["customer_id", "org_code"]],
    ),
    build_table(
        "sys_org_member",
        "组织成员关系",
        "platform",
        """
        org_id BIGINT UNSIGNED NOT NULL '组织 ID'
        user_id INT UNSIGNED NOT NULL '平台用户 ID'
        member_type VARCHAR(32) NOT NULL 'STUDENT 学生 / TEACHER 教工 / ADMIN 管理岗'
        member_role VARCHAR(32) NOT NULL DEFAULT '' '成员在组织内的职务'
        is_primary TINYINT(1) NOT NULL DEFAULT 0 '是否主组织'
        join_date DATE NULL '加入日期'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 在册 0 离册'
        """,
        indexes=[Index("idx_member_user", ["user_id", "member_type"])],
        unique_keys=[["org_id", "user_id", "member_type"]],
    ),
    build_table(
        "sys_data_scope",
        "数据权限范围",
        "platform",
        """
        role_id INT UNSIGNED NOT NULL '平台角色 sys_role.id'
        scope_type VARCHAR(32) NOT NULL 'ALL / CAMPUS / ORG_CHILD / ORG / CLASS / TEACH_CLASS / SELF / CUSTOM'
        scope_value VARCHAR(500) NOT NULL DEFAULT '' '自定义范围，org_id 逗号分隔'
        resource_type VARCHAR(64) NOT NULL DEFAULT '' '限定资源域，空为全部'
        """,
        unique_keys=[["role_id", "scope_type", "resource_type"]],
    ),
    build_table(
        "sys_code_rule",
        "编码规则",
        "platform",
        """
        rule_code VARCHAR(64) NOT NULL '规则编码，同租户内唯一'
        rule_name VARCHAR(128) NOT NULL '规则名称'
        prefix VARCHAR(32) NOT NULL DEFAULT '' '前缀'
        date_format VARCHAR(32) NOT NULL DEFAULT '' '日期格式，如 yyyyMMdd'
        seq_length INT NOT NULL DEFAULT 4 '流水号位数'
        seq_reset VARCHAR(16) NOT NULL DEFAULT 'DAY' '流水号重置周期：DAY / MONTH / YEAR / NEVER'
        current_value BIGINT NOT NULL DEFAULT 0 '当前流水值'
        resource_type VARCHAR(64) NOT NULL DEFAULT '' '适用资源域'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "rule_code"]],
    ),
    build_table(
        "sys_job",
        "定时任务",
        "platform",
        """
        job_name VARCHAR(128) NOT NULL '任务名称'
        job_group VARCHAR(64) NOT NULL DEFAULT 'DEFAULT' '任务分组'
        invoke_target VARCHAR(255) NOT NULL '调用目标标识'
        cron_expression VARCHAR(64) NOT NULL 'cron 表达式'
        misfire_policy VARCHAR(32) NOT NULL DEFAULT 'FIRE_NOW' '错过策略'
        concurrent_flag TINYINT(1) NOT NULL DEFAULT 0 '是否允许并发'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 暂停'
        last_run_time DATETIME NULL '上次执行时间'
        next_run_time DATETIME NULL '下次执行时间'
        """,
    ),
    build_table(
        "sys_file",
        "附件档案",
        "platform",
        """
        file_name VARCHAR(255) NOT NULL '原始文件名'
        file_path VARCHAR(500) NOT NULL '存储路径'
        file_size BIGINT NOT NULL DEFAULT 0 '字节大小'
        file_ext VARCHAR(32) NOT NULL DEFAULT '' '扩展名'
        content_type VARCHAR(128) NOT NULL DEFAULT '' 'MIME 类型'
        biz_type VARCHAR(64) NOT NULL DEFAULT '' '关联业务类型'
        biz_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联业务主键'
        checksum VARCHAR(128) NOT NULL DEFAULT '' '文件摘要'
        """,
        indexes=[Index("idx_file_biz", ["biz_type", "biz_id"])],
    ),
    build_table(
        "sys_template",
        "导入导出模板",
        "platform",
        """
        template_code VARCHAR(64) NOT NULL '模板编码，同租户内唯一'
        template_name VARCHAR(128) NOT NULL '模板名称'
        template_type VARCHAR(32) NOT NULL DEFAULT 'IMPORT' 'IMPORT 导入 / EXPORT 导出'
        resource_type VARCHAR(64) NOT NULL DEFAULT '' '适用资源域'
        file_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '模板文件 sys_file.id'
        field_mapping JSON NULL '字段映射配置'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "template_code"]],
    ),
    build_table(
        "sys_tenant_profile",
        "学校租户档案",
        "platform",
        """
        school_code VARCHAR(64) NOT NULL '学校编码，同租户内唯一'
        school_name VARCHAR(128) NOT NULL '学校全称'
        school_type VARCHAR(32) NOT NULL DEFAULT 'MIDDLE' 'MIDDLE 中学 / UNIVERSITY 大学 / PRIMARY 小学 / VOCATIONAL 职校'
        stage VARCHAR(32) NOT NULL DEFAULT 'MIDDLE' '学段：MIDDLE 中学 / UNIVERSITY 大学'
        education_years INT NOT NULL DEFAULT 3 '学制年数'
        term_pattern VARCHAR(20) NOT NULL DEFAULT 'SEMESTER' '学期制：SEMESTER 两学期 / TRIMESTER 三学期'
        week_start TINYINT NOT NULL DEFAULT 1 '周起始日：1 周一 7 周日'
        principal_user_id INT UNSIGNED NOT NULL DEFAULT 0 '校长 user_id'
        slogan VARCHAR(255) NOT NULL DEFAULT '' '校训'
        logo_url VARCHAR(500) NOT NULL DEFAULT '' '校徽地址'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "school_code"]],
    ),
    build_table(
        "sys_user_ext",
        "校园用户扩展档案",
        "platform",
        """
        user_id INT UNSIGNED NOT NULL '平台用户 ID'
        person_no VARCHAR(64) NOT NULL DEFAULT '' '工号 / 学号'
        person_type VARCHAR(32) NOT NULL 'STUDENT 学生 / TEACHER 教工 / PARENT 家长 / STAFF 职工'
        stage VARCHAR(32) NOT NULL DEFAULT '' '所属学段'
        org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '主组织 ID'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '主班级 ID'
        gender VARCHAR(8) NOT NULL DEFAULT '' '性别'
        birthday DATE NULL '出生日期'
        id_card VARCHAR(64) NOT NULL DEFAULT '' '证件号'
        phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        email VARCHAR(128) NOT NULL DEFAULT '' '电子邮箱'
        id_card_masked TINYINT(1) NOT NULL DEFAULT 1 '是否脱敏展示'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 在校 0 离校'
        """,
        unique_keys=[["customer_id", "user_id"]],
        indexes=[Index("idx_user_ext_type", ["person_type", "status"])],
    ),
]

TABLES = _TABLES
