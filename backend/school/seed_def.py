"""菜单与角色种子数据。

菜单树按蓝图 20 个功能域组织，写入平台 `sys_menu`（sub_code = 'school'），
组件路径写入 `sys_menu_component`，前端路由由菜单驱动动态生成。

角色沿用蓝图 2.1 节的 22 类定义，写入平台 `sys_role`（sub_code = 'school'），
数据权限范围写入 school 的 `sys_data_scope`。
"""
from __future__ import annotations

#: 菜单节点：(menu_code, parent_code, title, menu_type, route_path, component_key, permission_code, sort_no)
MENU_TREE = [
    # ---------------- D01 门户与工作台 ----------------
    ("school-dashboard", "", "智慧校园首页", "MENU", "/school/dashboard", "SchoolDashboard", "", 100),
    ("school-portal", "", "门户工作台", "DIR", "/school/portal/", "", "", 110),
    ("school-portal-todo", "school-portal", "待办中心", "MENU", "/school/portal/todo", "SchoolTodo", "school:wf:list", 111),
    ("school-portal-calendar", "school-portal", "校历日程", "MENU", "/school/portal/calendar", "SchoolCalendar", "school:cal:list", 112),
    ("school-portal-messages", "school-portal", "消息中心", "MENU", "/school/portal/messages", "SchoolMessages", "school:msg:list", 113),

    # ---------------- D02 教务管理 ----------------
    ("school-academic", "", "教务教学", "DIR", "/school/academic/", "", "", 200),
    ("school-academic-term", "school-academic", "学年学期", "MENU", "/school/academic/terms", "SchoolTerm", "school:edu:term:list", 201),
    ("school-academic-course", "school-academic", "课程管理", "MENU", "/school/academic/courses", "SchoolCourse", "school:edu:course:list", 202),
    ("school-academic-class", "school-academic", "班级管理", "MENU", "/school/academic/classes", "SchoolClass", "school:edu:class:list", 203),
    ("school-academic-schedule", "school-academic", "排课管理", "MENU", "/school/academic/schedules", "SchoolSchedule", "school:edu:schedule:list", 204),
    ("school-academic-exam", "school-academic", "考务管理", "MENU", "/school/academic/examPlans", "SchoolExamPlan", "school:edu:exam:list", 205),
    ("school-academic-score", "school-academic", "成绩管理", "MENU", "/school/academic/scores", "SchoolScore", "school:edu:score:list", 206),
    ("school-academic-textbook", "school-academic", "教材教辅", "MENU", "/school/academic/textbooks", "SchoolTextbook", "school:edu:textbook:list", 207),
    ("school-academic-workload", "school-academic", "教学工作量", "MENU", "/school/academic/workloads", "SchoolWorkload", "school:edu:workload:list", 208),
    ("school-academic-visit", "school-academic", "听课评课", "MENU", "/school/academic/lessonVisits", "SchoolLessonVisit", "school:edu:visit:list", 209),
    ("school-academic-eval", "school-academic", "课程评价", "MENU", "/school/academic/courseEvals", "SchoolCourseEval", "school:edu:eval:list", 210),
    ("school-academic-program", "school-academic", "培养方案", "MENU", "/school/academic/programs", "SchoolProgram", "school:edu:program:list", 211),

    # ---------------- D03 学工与学生管理 ----------------
    ("school-student", "", "学工管理", "DIR", "/school/student/", "", "", 300),
    ("school-student-profile", "school-student", "学生档案", "MENU", "/school/student/students", "SchoolStudent", "school:stu:student:list", 301),
    ("school-student-class", "school-student", "班级成员", "MENU", "/school/student/classMembers", "SchoolClassMember", "school:stu:class:list", 302),
    ("school-student-status", "school-student", "学籍异动", "MENU", "/school/student/statusChanges", "SchoolStatusChange", "school:stu:status:list", 303),
    ("school-student-attendance", "school-student", "考勤管理", "MENU", "/school/student/attendances", "SchoolAttendance", "school:stu:attendance:list", 304),
    ("school-student-leave", "school-student", "请假管理", "MENU", "/school/student/leaves", "SchoolLeave", "school:stu:leave:list", 305),
    ("school-student-award", "school-student", "奖惩管理", "MENU", "/school/student/awards", "SchoolAward", "school:stu:award:list", 306),
    ("school-student-punish", "school-student", "处分管理", "MENU", "/school/student/punishments", "SchoolPunish", "school:stu:punish:list", 307),
    ("school-student-aid", "school-student", "资助管理", "MENU", "/school/student/aidGrants", "SchoolAid", "school:stu:aid:list", 308),
    ("school-student-psych", "school-student", "心理健康", "MENU", "/school/student/psychRecords", "SchoolPsych", "school:stu:psych:list", 309),
    ("school-student-moral", "school-student", "德育量化", "MENU", "/school/student/moralScores", "SchoolMoral", "school:stu:moral:list", 310),
    ("school-student-eval", "school-student", "综合素质评价", "MENU", "/school/student/evaluations", "SchoolEvaluation", "school:stu:eval:list", 311),
    ("school-student-guardian", "school-student", "家校沟通", "MENU", "/school/student/guardians", "SchoolGuardian", "school:stu:guardian:list", 312),
    ("school-student-dorm", "school-student", "宿舍管理", "MENU", "/school/student/dorms", "SchoolDorm", "school:drm:room:list", 313),
    ("school-student-checkin", "school-student", "住宿登记", "MENU", "/school/student/checkins", "SchoolCheckin", "school:drm:checkin:list", 314),

    # ---------------- D04 科研就业 ----------------
    ("school-research", "", "科研就业", "DIR", "/school/research/", "", "", 400),
    ("school-research-project", "school-research", "科研项目", "MENU", "/school/research/projects", "SchoolResearchProject", "school:res:project:list", 401),
    ("school-research-achievement", "school-research", "科研成果", "MENU", "/school/research/achievements", "SchoolAchievement", "school:res:achievement:list", 402),
    ("school-research-lab", "school-research", "科研平台", "MENU", "/school/research/labs", "SchoolLab", "school:res:lab:list", 403),
    ("school-research-supervisor", "school-research", "导师管理", "MENU", "/school/research/supervisors", "SchoolSupervisor", "school:res:supervisor:list", 404),
    ("school-research-thesis", "school-research", "学位论文", "MENU", "/school/research/thesisTopics", "SchoolThesisTopic", "school:res:thesis:list", 405),
    ("school-research-employment", "school-research", "就业管理", "MENU", "/school/research/employments", "SchoolEmployment", "school:emp:employment:list", 406),
    ("school-research-recruit", "school-research", "招聘信息", "MENU", "/school/research/recruits", "SchoolRecruit", "school:emp:recruit:list", 407),

    # ---------------- D05 招生 ----------------
    ("school-admission", "", "招生管理", "DIR", "/school/admission/", "", "", 500),
    ("school-admission-plan", "school-admission", "招生计划", "MENU", "/school/admission/plans", "SchoolAdmissionPlan", "school:adm:plan:list", 501),
    ("school-admission-enroll", "school-admission", "报名管理", "MENU", "/school/admission/enrolls", "SchoolAdmissionEnroll", "school:adm:enroll:list", 502),
    ("school-admission-admit", "school-admission", "录取管理", "MENU", "/school/admission/admits", "SchoolAdmit", "school:adm:admit:list", 503),
    ("school-admission-checkin", "school-admission", "报到注册", "MENU", "/school/admission/checkins", "SchoolAdmissionCheckin", "school:adm:checkin:list", 504),
    ("school-admission-notice", "school-admission", "招生公告", "MENU", "/school/admission/notices", "SchoolAdmissionNotice", "school:adm:notice:list", 505),

    # ---------------- D06 人事 ----------------
    ("school-hr", "", "人事管理", "DIR", "/school/hr/", "", "", 600),
    ("school-hr-employee", "school-hr", "教职工档案", "MENU", "/school/hr/employees", "SchoolEmployee", "school:hr:employee:list", 601),
    ("school-hr-position", "school-hr", "岗位编制", "MENU", "/school/hr/positions", "SchoolPosition", "school:hr:position:list", 602),
    ("school-hr-contract", "school-hr", "劳动合同", "MENU", "/school/hr/contracts", "SchoolContract", "school:hr:contract:list", 603),
    ("school-hr-transfer", "school-hr", "人事异动", "MENU", "/school/hr/transfers", "SchoolTransfer", "school:hr:transfer:list", 604),
    ("school-hr-attendance", "school-hr", "教职工考勤", "MENU", "/school/hr/attendances", "SchoolHrAttendance", "school:hr:attendance:list", 605),
    ("school-hr-payroll", "school-hr", "薪酬代发", "MENU", "/school/hr/payrolls", "SchoolPayroll", "school:hr:payroll:list", 606),
    ("school-hr-performance", "school-hr", "考核评优", "MENU", "/school/hr/performances", "SchoolPerformance", "school:hr:performance:list", 607),
    ("school-hr-title", "school-hr", "职称评审", "MENU", "/school/hr/titles", "SchoolTitle", "school:hr:title:list", 608),
    ("school-hr-training", "school-hr", "培训发展", "MENU", "/school/hr/trainings", "SchoolTraining", "school:hr:training:list", 609),

    # ---------------- D07 总务与空间 ----------------
    ("school-space", "", "总务空间", "DIR", "/school/space/", "", "", 700),
    ("school-space-building", "school-space", "楼栋管理", "MENU", "/school/space/buildings", "SchoolBuilding", "school:spc:building:list", 701),
    ("school-space-floor", "school-space", "楼层管理", "MENU", "/school/space/floors", "SchoolFloor", "school:spc:floor:list", 702),
    ("school-space-room", "school-space", "空间主数据", "MENU", "/school/space/spaces", "SchoolSpace", "school:spc:space:list", 703),
    ("school-space-map", "school-space", "校园一张图", "MENU", "/school/space/map", "SchoolSpaceMap", "school:spc:space:list", 704),
    ("school-space-distribution", "school-space", "教室分布", "MENU", "/school/space/distribution", "SchoolDistribution", "school:spc:space:list", 705),
    ("school-space-booking", "school-space", "空间预约", "MENU", "/school/space/bookings", "SchoolBooking", "school:spc:booking:list", 706),
    ("school-space-energy", "school-space", "能耗管理", "MENU", "/school/space/energyReadings", "SchoolEnergy", "school:spc:energy:list", 707),
    ("school-asset", "", "资产采购", "DIR", "/school/asset/", "", "", 710),
    ("school-asset-category", "school-asset", "资产分类", "MENU", "/school/asset/categories", "SchoolAssetCategory", "school:ast:category:list", 711),
    ("school-asset-item", "school-asset", "资产台账", "MENU", "/school/asset/items", "SchoolAssetItem", "school:ast:item:list", 712),
    ("school-asset-transaction", "school-asset", "资产变动", "MENU", "/school/asset/transactions", "SchoolAssetTransaction", "school:ast:transaction:list", 713),
    ("school-asset-check", "school-asset", "资产盘点", "MENU", "/school/asset/checks", "SchoolAssetCheck", "school:ast:check:list", 714),
    ("school-asset-maintain", "school-asset", "资产维保", "MENU", "/school/asset/maintains", "SchoolAssetMaintain", "school:ast:maintain:list", 715),
    ("school-supplier", "school-asset", "供应商管理", "MENU", "/school/asset/suppliers", "SchoolSupplier", "school:proc:supplier:list", 716),
    ("school-requirement", "school-asset", "采购需求", "MENU", "/school/asset/requirements", "SchoolRequirement", "school:proc:requirement:list", 717),
    ("school-purchase", "school-asset", "采购订单", "MENU", "/school/asset/purchases", "SchoolPurchase", "school:proc:purchase:list", 718),
    ("school-receipt", "school-asset", "到货验收", "MENU", "/school/asset/receipts", "SchoolReceipt", "school:proc:receipt:list", 719),
    ("school-proc-contract", "school-asset", "采购合同", "MENU", "/school/asset/contracts", "SchoolProcContract", "school:proc:contract:list", 720),
    ("school-repair", "school-asset", "报修工单", "MENU", "/school/asset/repairs", "SchoolRepair", "school:proc:repair:list", 721),
    ("school-clean", "school-asset", "保洁管理", "MENU", "/school/asset/cleans", "SchoolClean", "school:proc:clean:list", 722),
    ("school-green", "school-asset", "绿化养护", "MENU", "/school/asset/greens", "SchoolGreen", "school:proc:green:list", 723),
    ("school-canteen", "school-asset", "餐饮管理", "MENU", "/school/asset/canteens", "SchoolCanteen", "school:cat:canteen:list", 724),
    ("school-traffic", "school-asset", "班车交通", "MENU", "/school/asset/lines", "SchoolTrafficLine", "school:traf:line:list", 725),

    # ---------------- D09 校园社区 ----------------
    ("school-cms", "", "校园社区", "DIR", "/school/cms/", "", "", 800),
    ("school-cms-notice", "school-cms", "校园公告", "MENU", "/school/cms/notices", "SchoolNotice", "school:cms:notice:list", 801),
    ("school-cms-board", "school-cms", "公告栏分组", "MENU", "/school/cms/boards", "SchoolBoard", "school:cms:board:list", 802),
    ("school-cms-topic", "school-cms", "校园论坛", "MENU", "/school/cms/topics", "SchoolTopic", "school:cms:topic:list", 803),
    ("school-cms-comment", "school-cms", "回复管理", "MENU", "/school/cms/comments", "SchoolComment", "school:cms:comment:list", 804),
    ("school-cms-report", "school-cms", "举报处理", "MENU", "/school/cms/reports", "SchoolReport", "school:cms:report:list", 805),
    ("school-cms-sensitive", "school-cms", "敏感词库", "MENU", "/school/cms/sensitiveWords", "SchoolSensitive", "school:cms:sensitive:list", 806),
    ("school-cms-alumnus", "school-cms", "校友会", "MENU", "/school/cms/alumnus", "SchoolAlumnus", "school:cms:alumnus:list", 807),

    # ---------------- D10 图书 ----------------
    ("school-library", "", "图书文献", "DIR", "/school/library/", "", "", 900),
    ("school-lib-book", "school-library", "馆藏图书", "MENU", "/school/library/books", "SchoolBook", "school:lib:book:list", 901),
    ("school-lib-copy", "school-library", "馆藏副本", "MENU", "/school/library/copies", "SchoolCopy", "school:lib:copy:list", 902),
    ("school-lib-lend", "school-library", "借阅管理", "MENU", "/school/library/lends", "SchoolLend", "school:lib:lend:list", 903),
    ("school-lib-reader", "school-library", "读者证", "MENU", "/school/library/readers", "SchoolReader", "school:lib:reader:list", 904),
    ("school-lib-seat", "school-library", "座位预约", "MENU", "/school/library/seats", "SchoolSeat", "school:lib:seat:list", 905),
    ("school-lib-purchase", "school-library", "荐购管理", "MENU", "/school/library/purchases", "SchoolLibPurchase", "school:lib:purchase:list", 906),

    # ---------------- D11 一卡通 ----------------
    ("school-ecard", "", "一卡通", "DIR", "/school/ecard/", "", "", 1000),
    ("school-ecard-account", "school-ecard", "卡账户管理", "MENU", "/school/ecard/accounts", "SchoolEcardAccount", "school:ecard:account:list", 1001),
    ("school-ecard-topup", "school-ecard", "充值记录", "MENU", "/school/ecard/topups", "SchoolEcardTopup", "school:ecard:topup:list", 1002),
    ("school-ecard-txn", "school-ecard", "消费流水", "MENU", "/school/ecard/transactions", "SchoolEcardTxn", "school:ecard:txn:list", 1003),
    ("school-ecard-subsidy", "school-ecard", "补贴发放", "MENU", "/school/ecard/subsidies", "SchoolEcardSubsidy", "school:ecard:subsidy:list", 1004),
    ("school-ecard-limit", "school-ecard", "消费限额", "MENU", "/school/ecard/limits", "SchoolEcardLimit", "school:ecard:limit:list", 1005),
    ("school-ecard-merchant", "school-ecard", "商户管理", "MENU", "/school/ecard/merchants", "SchoolEcardMerchant", "school:ecard:merchant:list", 1006),
    ("school-ecard-reconcile", "school-ecard", "对账管理", "MENU", "/school/ecard/reconciles", "SchoolEcardReconcile", "school:ecard:reconcile:list", 1007),

    # ---------------- D12 安防 ----------------
    ("school-security", "", "安防应急", "DIR", "/school/security/", "", "", 1100),
    ("school-sec-device", "school-security", "设备管理", "MENU", "/school/security/devices", "SchoolSecDevice", "school:sec:device:list", 1101),
    ("school-sec-access", "school-security", "门禁记录", "MENU", "/school/security/accessLogs", "SchoolSecAccessLog", "school:sec:access:list", 1102),
    ("school-sec-visitor", "school-security", "访客管理", "MENU", "/school/security/visitors", "SchoolVisitor", "school:sec:visitor:list", 1103),
    ("school-sec-patrol", "school-security", "巡更值班", "MENU", "/school/security/patrols", "SchoolPatrol", "school:sec:patrol:list", 1104),
    ("school-sec-hazard", "school-security", "消防隐患", "MENU", "/school/security/hazards", "SchoolHazard", "school:sec:hazard:list", 1105),
    ("school-sec-emergency", "school-security", "应急预案", "MENU", "/school/security/emergencies", "SchoolEmergency", "school:sec:emergency:list", 1106),
    ("school-sec-incident", "school-security", "安全事件", "MENU", "/school/security/incidents", "SchoolIncident", "school:sec:incident:list", 1107),

    # ---------------- D13 流程 ----------------
    ("school-workflow", "", "流程审批", "DIR", "/school/workflow/", "", "", 1200),
    ("school-wf-instance", "school-workflow", "流程实例", "MENU", "/school/workflow/instances", "SchoolWfInstance", "school:wf:instance:list", 1201),
    ("school-wf-task", "school-workflow", "待办任务", "MENU", "/school/workflow/tasks", "SchoolWfTask", "school:wf:task:list", 1202),
    ("school-wf-definition", "school-workflow", "流程定义", "MENU", "/school/workflow/definitions", "SchoolWfDefinition", "school:wf:definition:list", 1203),

    # ---------------- D14 活动 ----------------
    ("school-activity", "", "活动组织", "DIR", "/school/activity/", "", "", 1300),
    ("school-evt-activity", "school-activity", "活动管理", "MENU", "/school/activity/activities", "SchoolActivity", "school:evt:activity:list", 1301),
    ("school-evt-signup", "school-activity", "报名管理", "MENU", "/school/activity/signups", "SchoolSignup", "school:evt:signup:list", 1302),
    ("school-evt-award", "school-activity", "评优管理", "MENU", "/school/activity/awards", "SchoolEvtAward", "school:evt:award:list", 1303),
    ("school-vol-record", "school-activity", "志愿服务", "MENU", "/school/activity/volunteerRecords", "SchoolVolRecord", "school:vol:record:list", 1304),
    ("school-union", "school-activity", "学生组织", "MENU", "/school/activity/unions", "SchoolUnion", "school:stu:union:list", 1305),
    ("school-club", "school-activity", "社团管理", "MENU", "/school/activity/clubs", "SchoolClub", "school:club:info:list", 1306),

    # ---------------- D15 财务 ----------------
    ("school-finance", "", "财务收费", "DIR", "/school/finance/", "", "", 1400),
    ("school-fin-fee", "school-finance", "收费项目", "MENU", "/school/finance/feeItems", "SchoolFeeItem", "school:fin:fee:list", 1401),
    ("school-fin-bill", "school-finance", "账单管理", "MENU", "/school/finance/bills", "SchoolBill", "school:fin:bill:list", 1402),
    ("school-fin-payment", "school-finance", "缴费记录", "MENU", "/school/finance/payments", "SchoolPayment", "school:fin:payment:list", 1403),
    ("school-fin-arrears", "school-finance", "欠费管理", "MENU", "/school/finance/arrears", "SchoolArrears", "school:fin:arrears:list", 1404),
    ("school-fin-voucher", "school-finance", "财务凭证", "MENU", "/school/finance/vouchers", "SchoolVoucher", "school:fin:voucher:list", 1405),
    ("school-fin-budget", "school-finance", "预算管理", "MENU", "/school/finance/budgets", "SchoolBudget", "school:fin:budget:list", 1406),
    ("school-fin-reimburse", "school-finance", "经费报销", "MENU", "/school/finance/reimburses", "SchoolReimburse", "school:fin:reimburse:list", 1407),

    # ---------------- D16 数据中心 ----------------
    ("school-databoard", "", "数据预警", "DIR", "/school/databoard/", "", "", 1500),
    ("school-dwt-overview", "school-databoard", "领导驾驶舱", "MENU", "/school/databoard/overview", "SchoolDashboardBoard", "school:dwt:dashboard:list", 1501),
    ("school-dwt-warning", "school-databoard", "预警中心", "MENU", "/school/databoard/warnings", "SchoolWarning", "school:dwt:warning:list", 1502),
    ("school-dwt-indicator", "school-databoard", "指标体系", "MENU", "/school/databoard/indicators", "SchoolIndicator", "school:dwt:indicator:list", 1503),
    ("school-dwt-report", "school-databoard", "报表中心", "MENU", "/school/databoard/reports", "SchoolReport", "school:dwt:report:list", 1504),

    # ---------------- D17 消息 ----------------
    ("school-message", "", "消息中心", "DIR", "/school/message/", "", "", 1600),
    ("school-msg-template", "school-message", "消息模板", "MENU", "/school/message/templates", "SchoolMsgTemplate", "school:msg:template:list", 1601),
    ("school-msg-channel", "school-message", "通道配置", "MENU", "/school/message/channels", "SchoolMsgChannel", "school:msg:channel:list", 1602),
    ("school-msg-task", "school-message", "发送任务", "MENU", "/school/message/tasks", "SchoolMsgTask", "school:msg:task:list", 1603),
    ("school-msg-record", "school-message", "发送记录", "MENU", "/school/message/records", "SchoolMsgRecord", "school:msg:record:list", 1604),

    # ---------------- D18 教学资源 ----------------
    ("school-resource", "", "教学资源", "DIR", "/school/resource/", "", "", 1700),
    ("school-res-library", "school-resource", "资源库", "MENU", "/school/resource/resources", "SchoolResource", "school:edu:resource:list", 1701),
    ("school-res-question", "school-resource", "题库管理", "MENU", "/school/resource/questionBank", "SchoolQuestionBank", "school:edu:question:list", 1702),
    ("school-res-course", "school-resource", "在线课程", "MENU", "/school/resource/onlineCourses", "SchoolOnlineCourse", "school:edu:online:list", 1703),
    ("school-res-homework", "school-resource", "在线作业", "MENU", "/school/resource/homeworks", "SchoolHomework", "school:edu:homework:list", 1704),
    ("school-res-wrong", "school-resource", "错题本", "MENU", "/school/resource/wrongQuestions", "SchoolWrongQuestion", "school:edu:wrong:list", 1705),
    ("school-res-qa", "school-resource", "在线答疑", "MENU", "/school/resource/questions", "SchoolQa", "school:edu:qa:list", 1706),

    # ---------------- D19 平台治理 ----------------
    ("school-system", "", "平台治理", "DIR", "/school/system/", "", "", 1800),
    ("school-sys-profile", "school-system", "学校档案", "MENU", "/school/system/profile", "SchoolProfile", "school:sys:profile:list", 1801),
    ("school-sys-campus", "school-system", "校区管理", "MENU", "/school/system/campuses", "SchoolCampus", "school:sys:campus:list", 1802),
    ("school-sys-org", "school-system", "组织架构", "MENU", "/school/system/orgs", "SchoolOrg", "school:sys:org:list", 1803),
    ("school-sys-user", "school-system", "用户管理", "MENU", "/school/system/users", "SchoolUserExt", "school:sys:user:list", 1804),
    ("school-sys-scope", "school-system", "数据权限", "MENU", "/school/system/dataScopes", "SchoolDataScope", "school:sys:scope:list", 1805),
    ("school-sys-code", "school-system", "编码规则", "MENU", "/school/system/codeRules", "SchoolCodeRule", "school:sys:code:list", 1806),
    ("school-sys-job", "school-system", "定时任务", "MENU", "/school/system/jobs", "SchoolJob", "school:sys:job:list", 1807),
    ("school-sys-file", "school-system", "附件管理", "MENU", "/school/system/files", "SchoolFile", "school:sys:file:list", 1808),
    ("school-sys-template", "school-system", "导入模板", "MENU", "/school/system/templates", "SchoolTemplate", "school:sys:template:list", 1809),
    # 账号与权限管理（专属页面；注意与 school-sys-user 区分——后者是
    # sys_user_ext 校园扩展档案）。
    # route_path 与 schema_school_system_admin.sql 保持一致（存量库实际运行口径）。
    # 权限码与 backend/school/domains/system_admin.py 的 require_perm 逐一对齐；
    # 历史上的「菜单授权」单页（school-system-menu → SchoolMenuGrant）已下线，
    # 分配入口收敛在角色管理页弹窗内，其死菜单与死组件注册一并废除。
    ("school-system-account", "school-system", "账号管理", "MENU", "/school/system/account-manage", "SchoolAccountManage", "school:system:account:list", 1810),
    ("school-system-role", "school-system", "角色管理", "MENU", "/school/system/role-manage", "SchoolRoleManage", "school:system:role:list", 1811),
    # 按钮级权限码（BUTTON）：与 schema_school_system_admin.sql §3 完全同源，
    # 保证「存量库走 schema 脚本、演示库走 seed」两条路径种出同一套权限行。
    ("school-system-account-create", "school-system-account", "新增账号", "BUTTON", "", "", "school:system:account:create", 1813),
    ("school-system-account-update", "school-system-account", "编辑账号", "BUTTON", "", "", "school:system:account:update", 1814),
    ("school-system-account-delete", "school-system-account", "删除账号", "BUTTON", "", "", "school:system:account:delete", 1815),
    ("school-system-account-reset-pwd", "school-system-account", "重置密码", "BUTTON", "", "", "school:system:account:reset-pwd", 1816),
    ("school-system-account-assign", "school-system-account", "分配角色", "BUTTON", "", "", "school:system:account:assign", 1817),
    ("school-system-role-create", "school-system-role", "新增角色", "BUTTON", "", "", "school:system:role:create", 1818),
    ("school-system-role-update", "school-system-role", "编辑角色", "BUTTON", "", "", "school:system:role:update", 1819),
    ("school-system-role-delete", "school-system-role", "删除角色", "BUTTON", "", "", "school:system:role:delete", 1820),
    ("school-system-role-assign", "school-system-role", "分配菜单", "BUTTON", "", "", "school:system:role:assign", 1821),
    ("school-system-role-menu-list", "school-system-role", "菜单树", "BUTTON", "", "", "school:system:menu:list", 1822),
    ("school-system-role-menu-assign", "school-system-role", "保存菜单授权", "BUTTON", "", "", "school:system:menu:assign", 1823),
]

# ---------------------------------------------------------------------------
# 写动作按钮派生（期 2 写收敛，见 design/school-api-permission-hardening.md）
# ---------------------------------------------------------------------------
#: 需要显式写码的资源（以页面级 `:list` 码为锚点）。来源两路：
#: 1) ROLES 授权串已引用写动作码的资源——不登记则授权落不了库（既有缺口）；
#: 2) 方案 B 敏感资源——成绩 / 薪酬 / 资助 / 一卡通 / 录取 / 处分 / 合同。
#: 每个资源登记 create/update/delete 全套：governance._deny_reason 对
#: 已登记任意写码的资源取消 `:list` 代理回落，部分登记会让其余动作
#: （如 catalog DELETE）对所有角色意外收紧，因此必须整套登记。
#: 派生规则（与 schema_school_system_admin.sql §3.2 的 SQL 派生同源）：
#:   school:<mod>:<res>:list  →  按钮行挂其 MENU 行下，
#:   menu_code = <MENU 行 code>-<action>，permission_code = <list 码去 list 尾>-<action>。
WRITE_BUTTON_SOURCES = [
    # 教学（ROLES 引用：R002 edu:*、R003/R004 精确码）
    "school:edu:schedule:list", "school:edu:score:list", "school:edu:course:list",
    "school:edu:homework:list", "school:edu:visit:list",
    # 学工（ROLES 引用 + 敏感：资助 / 处分）
    "school:stu:attendance:list", "school:stu:leave:list", "school:stu:psych:list",
    "school:stu:aid:list", "school:stu:punish:list",
    # 校园社区（ROLES 引用：R008 学生发帖回帖）
    "school:cms:topic:list", "school:cms:comment:list",
    # 一卡通（B 敏感：ecard:* 全部 7 资源）
    "school:ecard:account:list", "school:ecard:limit:list", "school:ecard:merchant:list",
    "school:ecard:reconcile:list", "school:ecard:subsidy:list", "school:ecard:topup:list",
    "school:ecard:txn:list",
    # 人事（B 敏感：薪酬 / 合同）
    "school:hr:payroll:list", "school:hr:contract:list",
    # 招生（B 敏感：录取）
    "school:adm:admit:list",
    # 后勤采购（ROLES 引用：R013/R017）
    "school:proc:purchase:list", "school:proc:requirement:list",
    "school:proc:supplier:list", "school:proc:repair:list",
]

#: 动作 → 按钮标题
_WRITE_ACTION_TITLES = {
    "create": "新增",
    "update": "编辑",
    "delete": "删除",
}

def _derive_write_buttons(tree: list, sources: list) -> list:
    """按源清单从 MENU_TREE 的 :list 行派生 BUTTON 行。

    派生失败（源码无 MENU 行 / 码重复）直接抛错：种子同源不允许静默漂移。
    """
    rows = list(tree)
    codes = {r[0] for r in rows}
    perms = {r[6] for r in rows if r[6]}
    derived: list = []
    next_sort = 5000
    for source in sources:
        assert source in perms, f"写码源 {source} 在 MENU_TREE 无登记行（漂移）"
        host = next(r for r in rows if r[6] == source and r[3] == "MENU")
        assert host[0] in codes
        base = source[: -len("list")]  # school:<mod>:<res>:
        for action, title in _WRITE_ACTION_TITLES.items():
            menu_code = f"{host[0]}-{action}"
            perm = f"{base}{action}"
            assert menu_code not in codes, f"按钮码重复：{menu_code}"
            assert perm not in perms, f"权限码重复：{perm}"
            codes.add(menu_code)
            perms.add(perm)
            derived.append((menu_code, host[0], title, "BUTTON", "", "", perm, next_sort))
            next_sort += 1
    return derived

MENU_TREE.extend(_derive_write_buttons(MENU_TREE, WRITE_BUTTON_SOURCES))

#: 治理域按钮源：school-system 段的 8 个治理元数据资源（GOVERNANCE_TABLES）。
#: 与 schema_school_system_admin.sql §3.2 SQL 派生同源（来历见该设计文档 §7.5）。
#: 治理语义：governance.check_write_permission 对治理资源的派驻管理员
#: 治理特权旁路优先，这批按钮码使其余角色对治理元数据的写能力显式化
#: （登记后 :list 代理回落取消，与业务写码资源同一机制）。
GOVERNANCE_BUTTON_SOURCES = [
    "school:sys:campus:list", "school:sys:org:list", "school:sys:user:list",
    "school:sys:scope:list", "school:sys:code:list", "school:sys:job:list",
    "school:sys:file:list", "school:sys:template:list",
]

MENU_TREE.extend(_derive_write_buttons(MENU_TREE, GOVERNANCE_BUTTON_SOURCES))

#: 组件键 → 前端组件路径
COMPONENT_PATHS = {
    "SchoolDashboard": "dashboard/DashboardPage.vue",
    "SchoolTodo": "workflow/TodoPage.vue",
    "SchoolCalendar": "portal/CalendarPage.vue",
    "SchoolMessages": "portal/MessagePage.vue",
    "SchoolTerm": "academic/TermPage.vue",
    "SchoolCourse": "academic/CoursePage.vue",
    "SchoolClass": "academic/ClassPage.vue",
    "SchoolSchedule": "academic/SchedulePage.vue",
    "SchoolExamPlan": "academic/ExamPlanPage.vue",
    "SchoolScore": "academic/ScorePage.vue",
    "SchoolTextbook": "academic/TextbookPage.vue",
    "SchoolWorkload": "academic/WorkloadPage.vue",
    "SchoolLessonVisit": "academic/LessonVisitPage.vue",
    "SchoolCourseEval": "academic/CourseEvalPage.vue",
    "SchoolProgram": "academic/ProgramPage.vue",
    "SchoolStudent": "student/StudentPage.vue",
    "SchoolClassMember": "student/ClassMemberPage.vue",
    "SchoolStatusChange": "student/StatusChangePage.vue",
    "SchoolAttendance": "student/AttendancePage.vue",
    "SchoolLeave": "student/LeavePage.vue",
    "SchoolAward": "student/AwardPage.vue",
    "SchoolPunish": "student/PunishPage.vue",
    "SchoolAid": "student/AidPage.vue",
    "SchoolPsych": "student/PsychPage.vue",
    "SchoolMoral": "student/MoralPage.vue",
    "SchoolEvaluation": "student/EvaluationPage.vue",
    "SchoolGuardian": "student/GuardianPage.vue",
    "SchoolDorm": "student/DormPage.vue",
    "SchoolCheckin": "student/CheckinPage.vue",
    "SchoolResearchProject": "research/ProjectPage.vue",
    "SchoolAchievement": "research/AchievementPage.vue",
    "SchoolLab": "research/LabPage.vue",
    "SchoolSupervisor": "research/SupervisorPage.vue",
    "SchoolThesisTopic": "research/ThesisTopicPage.vue",
    "SchoolEmployment": "research/EmploymentPage.vue",
    "SchoolRecruit": "research/RecruitPage.vue",
    "SchoolAdmissionPlan": "admission/PlanPage.vue",
    "SchoolAdmissionEnroll": "admission/EnrollPage.vue",
    "SchoolAdmit": "admission/AdmitPage.vue",
    "SchoolAdmissionCheckin": "admission/CheckinPage.vue",
    "SchoolAdmissionNotice": "admission/NoticePage.vue",
    "SchoolEmployee": "hr/EmployeePage.vue",
    "SchoolPosition": "hr/PositionPage.vue",
    "SchoolContract": "hr/ContractPage.vue",
    "SchoolTransfer": "hr/TransferPage.vue",
    "SchoolHrAttendance": "hr/AttendancePage.vue",
    "SchoolPayroll": "hr/PayrollPage.vue",
    "SchoolPerformance": "hr/PerformancePage.vue",
    "SchoolTitle": "hr/TitlePage.vue",
    "SchoolTraining": "hr/TrainingPage.vue",
    "SchoolBuilding": "space/BuildingPage.vue",
    "SchoolFloor": "space/FloorPage.vue",
    "SchoolSpace": "space/SpacePage.vue",
    "SchoolSpaceMap": "space/MapPage.vue",
    "SchoolDistribution": "space/DistributionPage.vue",
    "SchoolBooking": "space/BookingPage.vue",
    "SchoolEnergy": "space/EnergyPage.vue",
    "SchoolAssetCategory": "asset/CategoryPage.vue",
    "SchoolAssetItem": "asset/ItemPage.vue",
    "SchoolAssetTransaction": "asset/TransactionPage.vue",
    "SchoolAssetCheck": "asset/CheckPage.vue",
    "SchoolAssetMaintain": "asset/MaintainPage.vue",
    "SchoolSupplier": "asset/SupplierPage.vue",
    "SchoolRequirement": "asset/RequirementPage.vue",
    "SchoolPurchase": "asset/PurchasePage.vue",
    "SchoolReceipt": "asset/ReceiptPage.vue",
    "SchoolProcContract": "asset/ContractPage.vue",
    "SchoolRepair": "asset/RepairPage.vue",
    "SchoolClean": "asset/CleanPage.vue",
    "SchoolGreen": "asset/GreenPage.vue",
    "SchoolCanteen": "asset/CanteenPage.vue",
    "SchoolTrafficLine": "asset/TrafficPage.vue",
    "SchoolNotice": "cms/NoticePage.vue",
    "SchoolBoard": "cms/BoardPage.vue",
    "SchoolTopic": "cms/TopicPage.vue",
    "SchoolComment": "cms/CommentPage.vue",
    "SchoolReport": "cms/ReportPage.vue",
    "SchoolSensitive": "cms/SensitivePage.vue",
    "SchoolAlumnus": "cms/AlumnusPage.vue",
    "SchoolBook": "library/BookPage.vue",
    "SchoolCopy": "library/CopyPage.vue",
    "SchoolLend": "library/LendPage.vue",
    "SchoolReader": "library/ReaderPage.vue",
    "SchoolSeat": "library/SeatPage.vue",
    "SchoolLibPurchase": "library/PurchasePage.vue",
    "SchoolEcardAccount": "ecard/AccountPage.vue",
    "SchoolEcardTopup": "ecard/TopupPage.vue",
    "SchoolEcardTxn": "ecard/TxnPage.vue",
    "SchoolEcardSubsidy": "ecard/SubsidyPage.vue",
    "SchoolEcardLimit": "ecard/LimitPage.vue",
    "SchoolEcardMerchant": "ecard/MerchantPage.vue",
    "SchoolEcardReconcile": "ecard/ReconcilePage.vue",
    "SchoolSecDevice": "security/DevicePage.vue",
    "SchoolSecAccessLog": "security/AccessLogPage.vue",
    "SchoolVisitor": "security/VisitorPage.vue",
    "SchoolPatrol": "security/PatrolPage.vue",
    "SchoolHazard": "security/HazardPage.vue",
    "SchoolEmergency": "security/EmergencyPage.vue",
    "SchoolIncident": "security/IncidentPage.vue",
    "SchoolWfInstance": "workflow/InstancePage.vue",
    "SchoolWfTask": "workflow/TaskPage.vue",
    "SchoolWfDefinition": "workflow/DefinitionPage.vue",
    "SchoolActivity": "activity/ActivityPage.vue",
    "SchoolSignup": "activity/SignupPage.vue",
    "SchoolEvtAward": "activity/AwardPage.vue",
    "SchoolVolRecord": "activity/VolRecordPage.vue",
    "SchoolUnion": "activity/UnionPage.vue",
    "SchoolClub": "activity/ClubPage.vue",
    "SchoolFeeItem": "finance/FeeItemPage.vue",
    "SchoolBill": "finance/BillPage.vue",
    "SchoolPayment": "finance/PaymentPage.vue",
    "SchoolArrears": "finance/ArrearsPage.vue",
    "SchoolVoucher": "finance/VoucherPage.vue",
    "SchoolBudget": "finance/BudgetPage.vue",
    "SchoolReimburse": "finance/ReimbursePage.vue",
    "SchoolDashboardBoard": "databoard/OverviewPage.vue",
    "SchoolWarning": "databoard/WarningPage.vue",
    "SchoolIndicator": "databoard/IndicatorPage.vue",
    "SchoolReport": "databoard/ReportPage.vue",
    "SchoolMsgTemplate": "message/TemplatePage.vue",
    "SchoolMsgChannel": "message/ChannelPage.vue",
    "SchoolMsgTask": "message/TaskPage.vue",
    "SchoolMsgRecord": "message/RecordPage.vue",
    "SchoolResource": "resource/ResourcePage.vue",
    "SchoolQuestionBank": "resource/QuestionBankPage.vue",
    "SchoolOnlineCourse": "resource/OnlineCoursePage.vue",
    "SchoolHomework": "resource/HomeworkPage.vue",
    "SchoolWrongQuestion": "resource/WrongQuestionPage.vue",
    "SchoolQa": "resource/QaPage.vue",
    "SchoolProfile": "system/ProfilePage.vue",
    "SchoolCampus": "system/CampusPage.vue",
    "SchoolOrg": "system/OrgPage.vue",
    "SchoolUserExt": "system/UserPage.vue",
    "SchoolDataScope": "system/DataScopePage.vue",
    "SchoolCodeRule": "system/CodeRulePage.vue",
    "SchoolJob": "system/JobPage.vue",
    "SchoolFile": "system/FilePage.vue",
    "SchoolTemplate": "system/TemplatePage.vue",
    "SchoolAccountManage": "system/AccountManagePage.vue",
    "SchoolRoleManage": "system/RoleManagePage.vue",
}

#: 角色：(role_code, role_name, data_scope, sort_no, 权限码列表)
ROLES = [
    ("R001", "校级领导", "ALL", 1, ["*"]),
    ("R002", "教务管理员", "ORG_CHILD", 2, [
        "school:edu:*", "school:stu:attendance:list", "school:stu:attendance:update",
        "school:stu:attendance:create", "school:stu:attendance:delete",
        "school:stu:leave:list", "school:stu:leave:update",
        "school:stu:leave:create", "school:stu:leave:delete",
        "school:spc:space:list", "school:spc:booking:list",
        "school:wf:*", "school:dwt:*", "school:cal:*",
    ]),
    ("R003", "教研组长", "ORG", 3, [
        "school:edu:course:list", "school:edu:course:update", "school:edu:course:create",
        "school:edu:class:list", "school:edu:schedule:list", "school:edu:schedule:update",
        "school:edu:schedule:create", "school:edu:workload:list",
        "school:edu:visit:list", "school:edu:visit:update", "school:edu:visit:create",
        "school:edu:eval:list",
    ]),
    ("R004", "任课教师", "TEACH_CLASS", 4, [
        "school:edu:course:list", "school:edu:schedule:list", "school:edu:score:list",
        "school:edu:score:update", "school:edu:score:create",
        "school:edu:textbook:list", "school:edu:workload:list",
        "school:stu:attendance:list", "school:stu:attendance:update",
        "school:stu:attendance:create", "school:stu:student:list",
        "school:edu:homework:list", "school:edu:homework:update",
        "school:edu:homework:create", "school:edu:homework:delete",
        "school:wf:instance:list", "school:wf:task:list",
    ]),
    ("R005", "班主任", "CLASS", 5, [
        "school:stu:*", "school:edu:schedule:list", "school:edu:score:list",
        "school:edu:course:list", "school:wf:task:list", "school:wf:instance:list",
        "school:cal:*", "school:cms:notice:list",
    ]),
    ("R006", "德育处", "ORG_CHILD", 6, [
        "school:stu:*", "school:edu:schedule:list", "school:edu:score:list",
        "school:wf:task:list", "school:dwt:warning:list", "school:cms:notice:*",
    ]),
    ("R007", "辅导员", "CLASS", 7, [
        "school:stu:student:list", "school:stu:attendance:list", "school:stu:attendance:update",
        "school:stu:attendance:create", "school:stu:leave:list", "school:stu:leave:update",
        "school:stu:leave:create", "school:stu:guardian:list",
        "school:stu:aid:list", "school:stu:aid:create", "school:stu:aid:update",
        "school:stu:psych:list", "school:stu:eval:list",
        "school:wf:task:list", "school:dorm:*",
    ]),
    ("R008", "学生", "SELF", 8, [
        "school:edu:schedule:list", "school:edu:score:list", "school:stu:attendance:list",
        "school:stu:leave:list", "school:stu:leave:create", "school:cms:topic:list",
        "school:cms:topic:create", "school:cms:topic:update", "school:cms:comment:create",
        "school:lib:book:list", "school:ecard:txn:list", "school:wf:instance:list",
    ]),
    ("R009", "家长", "SELF", 9, [
        "school:stu:attendance:list", "school:stu:leave:list", "school:stu:leave:create",
        "school:cms:notice:list", "school:ecard:txn:list",
    ]),
    ("R010", "宿管员", "ORG", 10, [
        "school:drm:*", "school:stu:student:list", "school:drm:checkin:list",
    ]),
    ("R011", "餐饮管理员", "ORG", 11, [
        "school:cat:*", "school:ecard:merchant:list", "school:ecard:txn:list",
    ]),
    ("R012", "物业主管", "ORG_CHILD", 12, [
        "school:spc:*", "school:ast:*", "school:proc:*", "school:traf:*", "school:cat:*",
        "school:wf:task:list",
    ]),
    ("R013", "维修工", "SELF", 13, [
        "school:proc:repair:list", "school:proc:repair:update", "school:proc:repair:create",
        "school:spc:space:list",
    ]),
    ("R014", "保卫处", "ORG", 14, [
        "school:sec:*", "school:spc:space:list",
    ]),
    ("R015", "财务人员", "ALL", 15, [
        "school:fin:*", "school:ecard:reconcile:list", "school:ecard:reconcile:update",
        "school:proc:contract:list", "school:wf:task:list",
    ]),
    ("R016", "资产管理员", "ORG_CHILD", 16, [
        "school:ast:*", "school:spc:space:list", "school:proc:receipt:list",
    ]),
    ("R017", "采购员", "ORG", 17, [
        "school:proc:supplier:list", "school:proc:supplier:update", "school:proc:supplier:create",
        "school:proc:requirement:list", "school:proc:requirement:update",
        "school:proc:requirement:create", "school:proc:purchase:list",
        "school:proc:purchase:update", "school:proc:purchase:create",
        "school:proc:receipt:list", "school:ast:item:list",
    ]),
    ("R018", "图书管理员", "ORG", 18, ["school:lib:*"]),
    ("R019", "一卡通管理员", "ALL", 19, [
        "school:ecard:*", "school:cat:canteen:list", "school:fin:bill:list",
    ]),
    ("R020", "心理咨询师", "CLASS", 20, [
        "school:stu:psych:list", "school:stu:psych:create", "school:stu:psych:update",
        "school:stu:student:list", "school:dwt:warning:list",
    ]),
    ("R021", "校友", "SELF", 21, [
        "school:cms:alumnus:list", "school:cms:notice:list", "school:cms:topic:list",
    ]),
    ("R022", "系统管理员", "ALL", 22, ["*"]),
]

#: 字典：(dict_code, dict_name, [(item_value, item_label), ...])
DICTS = [
    ("school_space_type", "空间类型", [
        ("CLASSROOM", "教室"), ("LAB", "实验室"), ("OFFICE", "教师办公室"),
        ("MEETING", "会议室"), ("LIBRARY", "阅览区"), ("GYM", "运动场"),
        ("DORM", "宿舍"), ("DINING", "餐厅"), ("STORE", "库房"), ("OTHER", "其他"),
    ]),
    ("school_gender", "性别", [("男", "男"), ("女", "女")]),
    ("school_yes_no", "是否", [("1", "是"), ("0", "否")]),
    ("school_student_status", "学籍状态", [
        ("ENROLLED", "在籍"), ("SUSPENDED", "休学"), ("TRANSFERRED", "转学"),
        ("GRADUATED", "毕业"), ("DROPPED", "退学"),
    ]),
    ("school_attend_type", "考勤类型", [
        ("PRESENT", "出勤"), ("LATE", "迟到"), ("EARLY", "早退"),
        ("ABSENT", "缺勤"), ("LEAVE", "请假"), ("EXEMPT", "免修"),
    ]),
    ("school_leave_type", "请假类型", [
        ("SICK", "病假"), ("PERSONAL", "事假"), ("AFFAIR", "公假"),
        ("HOME", "回家"), ("CAMP", "活动"), ("OTHER", "其他"),
    ]),
    ("school_wf_biz_type", "流程业务类型", [
        ("LEAVE", "请假"), ("REIMBURSE", "报销"), ("SEAL", "用章"),
        ("CERTIFICATE", "证明开具"), ("CONTRACT", "合同审批"), ("PURCHASE", "采购"),
        ("REPAIR", "报修"), ("BOOKING", "空间预约"), ("STATUS_CHANGE", "学籍异动"),
        ("HR_TRANSFER", "人事异动"),
    ]),
    ("school_warn_type", "预警类型", [
        ("ACADEMIC", "学业预警"), ("AID", "资助预警"), ("PSYCH", "心理预警"),
        ("SAFETY", "安全预警"), ("PHYSICAL", "体质预警"), ("ATTENDANCE", "考勤预警"),
    ]),
    ("school_repair_type", "报修类型", [
        ("ELECTRIC", "电气"), ("PLUMBING", "水暖"), ("FURNITURE", "家具"),
        ("AIRCOND", "空调"), ("STRUCTURE", "土建"), ("OTHER", "其他"),
    ]),
    ("school_repair_status", "工单状态", [
        ("PENDING", "待受理"), ("ACCEPTED", "已受理"), ("PROCESSING", "处理中"),
        ("FINISHED", "已完工"), ("CONFIRMED", "已验收"), ("CANCELED", "已取消"),
    ]),
    ("school_notice_scope", "公告范围", [
        ("ALL", "全校"), ("CAMPUS", "校区"), ("ORG", "组织"),
        ("CLASS", "班级"), ("ROLE", "角色"), ("USER", "指定人员"),
    ]),
    ("school_stage", "学段", [("MIDDLE", "中学"), ("UNIVERSITY", "大学")]),
    ("school_employee_type", "教职工类型", [
        ("TEACHER", "教师"), ("ADMIN", "行政"), ("SUPPORT", "后勤"),
        ("TECHNICIAN", "技工"), ("LEADER", "领导"),
    ]),
]
