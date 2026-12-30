CREATE TABLE IF NOT EXISTS ledger_db_resource (
  id BIGINT PRIMARY KEY,
  name VARCHAR(100) NOT NULL COMMENT '分布式数据库名称',
  public_ip VARCHAR(64) NOT NULL COMMENT '公网IP',
  private_ip VARCHAR(64) NULL COMMENT '内网IP',
  owner_name VARCHAR(64) NOT NULL COMMENT '负责人',
  status VARCHAR(32) NOT NULL DEFAULT 'NORMAL' COMMENT '状态：NORMAL/WARNING/DANGER/OFFLINE',
  monitor_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '监控可用状态：PENDING/NORMAL/ABNORMAL',
  monitor_message VARCHAR(500) NULL COMMENT '监控接入说明或失败原因',
  monitor_last_checked_at DATETIME NULL COMMENT '最近监控校验时间',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_db_resource_name (name),
  KEY idx_db_resource_owner (owner_name),
  KEY idx_db_resource_status (status),
  KEY idx_db_resource_monitor_status (monitor_status),
  KEY idx_db_resource_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据台账-分布式数据库资源';

CREATE TABLE IF NOT EXISTS ledger_db_monitor_node (
  id BIGINT PRIMARY KEY,
  resource_id BIGINT NOT NULL COMMENT '数据库资源ID',
  node_name VARCHAR(100) NOT NULL COMMENT '节点名称',
  node_role VARCHAR(32) NOT NULL DEFAULT 'PRIMARY' COMMENT '节点角色',
  private_ip VARCHAR(64) NOT NULL COMMENT '节点内网IP',
  public_ip VARCHAR(64) NULL COMMENT '节点公网IP',
  database_type VARCHAR(64) NULL COMMENT '数据库类型',
  node_exporter_target VARCHAR(128) NULL COMMENT 'node exporter目标',
  db_exporter_target VARCHAR(128) NULL COMMENT '数据库exporter目标',
  node_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '节点接入状态',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL, updated_by BIGINT NULL, deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_monitor_node_resource (resource_id), KEY idx_monitor_node_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据库监控接入节点';

CREATE TABLE IF NOT EXISTS ledger_db_monitoring_config (
  id BIGINT PRIMARY KEY,
  resource_id BIGINT NOT NULL,
  prometheus_base_url VARCHAR(500) NOT NULL,
  prometheus_auth_ref VARCHAR(128) NULL,
  node_target_selector JSON NOT NULL,
  database_target_selector JSON NOT NULL,
  database_type VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'UNCONFIGURED',
  last_checked_at DATETIME NULL,
  last_error_message VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_db_monitoring_config_resource (resource_id, deleted),
  KEY idx_db_monitoring_config_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据库资源 Prometheus 监控配置';

CREATE TABLE IF NOT EXISTS ledger_business_system (
  id BIGINT PRIMARY KEY,
  name VARCHAR(100) NOT NULL COMMENT '业务系统名称',
  database_id BIGINT NULL COMMENT '关联分布式数据库ID',
  owner_name VARCHAR(64) NOT NULL COMMENT '负责人',
  status VARCHAR(32) NOT NULL DEFAULT 'NORMAL' COMMENT '状态：NORMAL/WARNING/DANGER/OFFLINE',
  access_url VARCHAR(255) NULL COMMENT '访问地址',
  remark VARCHAR(500) NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_business_name (name),
  KEY idx_business_owner (owner_name),
  KEY idx_business_status (status),
  KEY idx_business_database (database_id),
  KEY idx_business_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据台账-业务系统';

CREATE TABLE IF NOT EXISTS ledger_business_system_db (
  id BIGINT PRIMARY KEY,
  business_system_id BIGINT NOT NULL COMMENT '业务系统ID',
  db_resource_id BIGINT NOT NULL COMMENT '分布式数据库资源ID',
  relation_type VARCHAR(32) NOT NULL DEFAULT 'PRIMARY' COMMENT '关系类型：PRIMARY/STANDBY/LOG/ANALYSIS',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_business_system_db_relation (business_system_id, db_resource_id, relation_type, deleted),
  KEY idx_business_system_db_system (business_system_id),
  KEY idx_business_system_db_resource (db_resource_id),
  KEY idx_business_system_db_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据台账-业务系统数据库关联';

CREATE TABLE IF NOT EXISTS bus_system_data_record (
  id BIGINT PRIMARY KEY,
  system_id BIGINT NOT NULL COMMENT '业务系统ID，对应 ledger_business_system.id',
  collected_at DATETIME NOT NULL COMMENT '业务数据收集时间',
  total_size_bytes BIGINT NOT NULL COMMENT '收集数据总大小，单位字节',
  collect_status VARCHAR(30) NOT NULL COMMENT '收集状态：SUCCESS/FAILED',
  file_name VARCHAR(255) NOT NULL COMMENT '演示数据文件名',
  record_summary VARCHAR(500) NULL COMMENT '收集摘要',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_bus_system_data_record_system_time (system_id, collected_at),
  KEY idx_bus_system_data_record_status (collect_status),
  KEY idx_bus_system_data_record_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='业务系统业务数据收集记录';

CREATE TABLE IF NOT EXISTS db_instance_metric (
  id BIGINT PRIMARY KEY,
  db_instance_id BIGINT NOT NULL COMMENT '数据库实例ID，对应 ledger_db_resource.id',
  sampled_at DATETIME NOT NULL COMMENT '指标采样时间',
  cpu_usage DECIMAL(5,2) NOT NULL COMMENT 'CPU利用率，百分比',
  memory_usage DECIMAL(5,2) NOT NULL COMMENT '内存使用占比，百分比',
  disk_iops INT NOT NULL COMMENT '磁盘IOPS',
  cache_hit_rate DECIMAL(5,2) NOT NULL COMMENT '缓存命中率，百分比',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_db_instance_metric_instance_time (db_instance_id, sampled_at),
  KEY idx_db_instance_metric_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据库实例指标采样记录';

CREATE TABLE IF NOT EXISTS db_instance_log (
  id BIGINT PRIMARY KEY,
  db_instance_id BIGINT NOT NULL COMMENT '数据库实例ID，对应 ledger_db_resource.id',
  logged_at DATETIME NOT NULL COMMENT '日志时间',
  log_level VARCHAR(20) NOT NULL COMMENT '日志级别：INFO/WARN/ERROR',
  log_content VARCHAR(1000) NOT NULL COMMENT '日志内容',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_db_instance_log_instance_time (db_instance_id, logged_at),
  KEY idx_db_instance_log_level (log_level),
  KEY idx_db_instance_log_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='数据库实例服务器日志';

CREATE TABLE IF NOT EXISTS sys_user (
  id BIGINT PRIMARY KEY,
  username VARCHAR(64) NOT NULL COMMENT '登录账号',
  password_hash VARCHAR(100) NOT NULL COMMENT 'BCrypt密码密文',
  real_name VARCHAR(64) NOT NULL COMMENT '姓名',
  avatar_url VARCHAR(500) NULL COMMENT '头像地址',
  department VARCHAR(100) NULL COMMENT '部门',
  phone VARCHAR(32) NULL COMMENT '手机号',
  email VARCHAR(128) NULL COMMENT '邮箱',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  remark VARCHAR(500) NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_sys_user_username_deleted (username, deleted),
  KEY idx_sys_user_real_name (real_name),
  KEY idx_sys_user_status (status),
  KEY idx_sys_user_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统用户';

CREATE TABLE IF NOT EXISTS sys_role (
  id BIGINT PRIMARY KEY,
  role_code VARCHAR(64) NOT NULL COMMENT '角色编码',
  role_name VARCHAR(64) NOT NULL COMMENT '角色名称',
  data_scope VARCHAR(32) NOT NULL DEFAULT 'ALL' COMMENT '数据权限：ALL/DEPARTMENT/SELF/CUSTOM',
  data_scope_config VARCHAR(500) NULL COMMENT '自定义数据权限配置',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  remark VARCHAR(500) NULL COMMENT '备注/权限预留描述',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_sys_role_code_deleted (role_code, deleted),
  KEY idx_sys_role_status (status),
  KEY idx_sys_role_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统角色';

CREATE TABLE IF NOT EXISTS sys_user_role (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL COMMENT '用户ID',
  role_id BIGINT NOT NULL COMMENT '角色ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_sys_user_role_unique_lookup (user_id, role_id, deleted),
  KEY idx_sys_user_role_user (user_id),
  KEY idx_sys_user_role_role (role_id),
  KEY idx_sys_user_role_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户角色关系';

CREATE TABLE IF NOT EXISTS sys_menu (
  id BIGINT PRIMARY KEY,
  parent_id BIGINT NOT NULL DEFAULT 0 COMMENT '父级菜单ID，0表示根节点',
  menu_type VARCHAR(32) NOT NULL COMMENT '类型：MENU/BUTTON',
  menu_name VARCHAR(64) NOT NULL COMMENT '菜单或按钮名称',
  permission_code VARCHAR(128) NULL COMMENT '权限编码',
  route_path VARCHAR(255) NULL COMMENT '前端路由',
  component_path VARCHAR(255) NULL COMMENT '前端组件路径预留',
  icon VARCHAR(64) NULL COMMENT '图标',
  sort_order INT NOT NULL DEFAULT 0 COMMENT '排序',
  visible TINYINT NOT NULL DEFAULT 1 COMMENT '是否显示',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  remark VARCHAR(500) NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_sys_menu_permission_deleted (permission_code, deleted),
  KEY idx_sys_menu_parent (parent_id),
  KEY idx_sys_menu_type (menu_type),
  KEY idx_sys_menu_status (status),
  KEY idx_sys_menu_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统菜单与按钮权限';

CREATE TABLE IF NOT EXISTS sys_role_menu (
  id BIGINT PRIMARY KEY,
  role_id BIGINT NOT NULL COMMENT '角色ID',
  menu_id BIGINT NOT NULL COMMENT '菜单ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_sys_role_menu_unique_lookup (role_id, menu_id, deleted),
  KEY idx_sys_role_menu_role (role_id),
  KEY idx_sys_role_menu_menu (menu_id),
  KEY idx_sys_role_menu_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色菜单权限关系';

CREATE TABLE IF NOT EXISTS login_log (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NULL COMMENT '用户ID，账号不存在时为空',
  username VARCHAR(100) NOT NULL COMMENT '登录账号',
  login_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '登录时间',
  login_ip VARCHAR(100) NULL COMMENT '登录IP',
  device_info VARCHAR(500) NULL COMMENT '客户端信息',
  login_status VARCHAR(30) NOT NULL COMMENT '登录状态：SUCCESS/FAILED',
  failure_reason VARCHAR(500) NULL COMMENT '失败原因',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_login_log_username_time (username, login_time),
  KEY idx_login_log_user (user_id),
  KEY idx_login_log_status (login_status),
  KEY idx_login_log_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='登录日志';

CREATE TABLE IF NOT EXISTS operation_log (
  id BIGINT PRIMARY KEY,
  operator_id BIGINT NULL COMMENT '操作人ID',
  operator_name_snapshot VARCHAR(100) NULL COMMENT '操作人姓名快照',
  module_name VARCHAR(100) NOT NULL COMMENT '模块名称',
  operation_type VARCHAR(50) NOT NULL COMMENT '操作类型',
  target_type VARCHAR(50) NULL COMMENT '操作对象类型',
  target_id BIGINT NULL COMMENT '操作对象ID',
  operation_content TEXT NULL COMMENT '操作内容摘要',
  operation_result VARCHAR(30) NOT NULL COMMENT '操作结果：SUCCESS/FAILED',
  error_message TEXT NULL COMMENT '失败原因',
  request_ip VARCHAR(100) NULL COMMENT '请求IP',
  user_agent VARCHAR(500) NULL COMMENT '客户端信息',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_operation_log_operator_time (operator_id, created_at),
  KEY idx_operation_log_module (module_name),
  KEY idx_operation_log_type (operation_type),
  KEY idx_operation_log_result (operation_result),
  KEY idx_operation_log_target (target_type, target_id),
  KEY idx_operation_log_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志';

CREATE TABLE IF NOT EXISTS sys_dict_type (
  id BIGINT PRIMARY KEY,
  dict_code VARCHAR(100) NOT NULL COMMENT '字典编码',
  dict_name VARCHAR(100) NOT NULL COMMENT '字典名称',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  remark VARCHAR(500) NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_sys_dict_type_code_deleted (dict_code, deleted),
  KEY idx_sys_dict_type_name (dict_name),
  KEY idx_sys_dict_type_status (status),
  KEY idx_sys_dict_type_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统字典类型';

CREATE TABLE IF NOT EXISTS sys_dict_item (
  id BIGINT PRIMARY KEY,
  dict_code VARCHAR(100) NOT NULL COMMENT '字典编码',
  item_value VARCHAR(100) NOT NULL COMMENT '字典项值',
  item_label VARCHAR(100) NOT NULL COMMENT '字典项显示名称',
  tag_type VARCHAR(32) NULL COMMENT '前端标签类型：success/warning/danger/info/primary',
  sort_order INT NOT NULL DEFAULT 0 COMMENT '排序',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  remark VARCHAR(500) NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_sys_dict_item_value_deleted (dict_code, item_value, deleted),
  KEY idx_sys_dict_item_code (dict_code),
  KEY idx_sys_dict_item_label (item_label),
  KEY idx_sys_dict_item_status (status),
  KEY idx_sys_dict_item_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统字典项';

CREATE TABLE IF NOT EXISTS sys_config (
  id BIGINT PRIMARY KEY,
  config_key VARCHAR(100) NOT NULL COMMENT '配置键',
  config_name VARCHAR(100) NOT NULL COMMENT '配置名称',
  config_value TEXT NULL COMMENT '配置值',
  config_type VARCHAR(32) NOT NULL DEFAULT 'TEXT' COMMENT '配置类型：TEXT/NUMBER/BOOLEAN/JSON',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  remark VARCHAR(500) NULL COMMENT '备注',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_sys_config_key_deleted (config_key, deleted),
  KEY idx_sys_config_name (config_name),
  KEY idx_sys_config_type (config_type),
  KEY idx_sys_config_status (status),
  KEY idx_sys_config_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统配置';

CREATE TABLE IF NOT EXISTS system_announcement (
  id BIGINT PRIMARY KEY,
  first_message VARCHAR(160) NOT NULL,
  second_message VARCHAR(160) NOT NULL DEFAULT '',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统公告';

CREATE TABLE IF NOT EXISTS system_notification (
  id BIGINT PRIMARY KEY,
  receiver_id BIGINT NOT NULL COMMENT '接收用户ID',
  receiver_name_snapshot VARCHAR(100) NULL COMMENT '接收人姓名快照',
  title VARCHAR(200) NOT NULL COMMENT '通知标题',
  content TEXT NULL COMMENT '通知内容',
  notice_type VARCHAR(50) NOT NULL COMMENT '通知类型：SYSTEM/ALERT/TASK/SECURITY',
  priority VARCHAR(30) NOT NULL DEFAULT 'NORMAL' COMMENT '优先级：LOW/NORMAL/HIGH',
  read_status VARCHAR(30) NOT NULL DEFAULT 'UNREAD' COMMENT '阅读状态：UNREAD/READ',
  read_at DATETIME NULL COMMENT '阅读时间',
  business_type VARCHAR(50) NULL COMMENT '关联业务类型',
  business_id BIGINT NULL COMMENT '关联业务ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_notification_receiver_read (receiver_id, read_status),
  KEY idx_notification_receiver_time (receiver_id, created_at),
  KEY idx_notification_type (notice_type),
  KEY idx_notification_priority (priority),
  KEY idx_notification_business (business_type, business_id),
  KEY idx_notification_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统通知';

CREATE TABLE IF NOT EXISTS ai_model (
  id BIGINT PRIMARY KEY,
  model_code VARCHAR(100) NOT NULL COMMENT '模型编码',
  model_name VARCHAR(100) NOT NULL COMMENT '模型名称',
  model_type VARCHAR(50) NOT NULL COMMENT '模型类型：FAULT_PREDICTION/DEFECT_DETECTION/PERFORMANCE_OPTIMIZATION/GENERAL',
  model_version VARCHAR(50) NULL COMMENT '模型版本',
  provider VARCHAR(100) NULL COMMENT '模型供应方',
  description TEXT NULL COMMENT '模型说明',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_ai_model_code_deleted (model_code, deleted),
  KEY idx_ai_model_type (model_type),
  KEY idx_ai_model_status (status),
  KEY idx_ai_model_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI模型配置';

CREATE TABLE IF NOT EXISTS ai_task (
  id BIGINT PRIMARY KEY,
  task_code VARCHAR(100) NOT NULL COMMENT '任务编码',
  task_name VARCHAR(150) NOT NULL COMMENT '任务名称',
  task_type VARCHAR(50) NOT NULL COMMENT '任务类型：FAULT_PREDICTION/DEFECT_DETECTION/PERFORMANCE_OPTIMIZATION',
  model_id BIGINT NULL COMMENT 'AI模型ID',
  model_name_snapshot VARCHAR(100) NULL COMMENT 'AI模型名称快照',
  target_type VARCHAR(50) NOT NULL COMMENT '目标类型：BUSINESS_SYSTEM/DB_RESOURCE',
  target_id BIGINT NOT NULL COMMENT '目标ID',
  target_name_snapshot VARCHAR(150) NOT NULL COMMENT '目标名称快照',
  metric_codes TEXT NULL COMMENT '指标编码，逗号分隔',
  param_json TEXT NULL COMMENT '任务参数JSON',
  schedule_rule TEXT NULL COMMENT '调度规则JSON',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  last_exec_time DATETIME NULL COMMENT '最近执行时间',
  next_exec_time DATETIME NULL COMMENT '下次执行时间',
  execution_count INT NOT NULL DEFAULT 0 COMMENT '执行次数',
  result_count INT NOT NULL DEFAULT 0 COMMENT '结果数量',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_ai_task_code_deleted (task_code, deleted),
  KEY idx_ai_task_type (task_type),
  KEY idx_ai_task_target (target_type, target_id),
  KEY idx_ai_task_status (status),
  KEY idx_ai_task_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI任务配置';

CREATE TABLE IF NOT EXISTS task_exec_record (
  id BIGINT PRIMARY KEY,
  task_id BIGINT NOT NULL COMMENT '任务ID',
  task_type VARCHAR(50) NOT NULL COMMENT '任务类型',
  task_name_snapshot VARCHAR(150) NULL COMMENT '任务名称快照',
  execution_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '执行状态：PENDING/RUNNING/SUCCESS/FAILED',
  trigger_type VARCHAR(32) NOT NULL DEFAULT 'MANUAL' COMMENT '触发方式：MANUAL/SCHEDULED',
  start_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '开始时间',
  end_time DATETIME NULL COMMENT '结束时间',
  input_start_time DATETIME NULL COMMENT '输入数据开始时间',
  input_end_time DATETIME NULL COMMENT '输入数据结束时间',
  result_count INT NOT NULL DEFAULT 0 COMMENT '结果数量',
  error_message TEXT NULL COMMENT '错误信息',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_task_exec_task (task_id),
  KEY idx_task_exec_type_status (task_type, execution_status),
  KEY idx_task_exec_time (start_time),
  KEY idx_task_exec_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI任务执行记录';

CREATE TABLE IF NOT EXISTS kb_instance (
  id BIGINT PRIMARY KEY,
  knowledge_code VARCHAR(100) NOT NULL COMMENT '知识编码',
  knowledge_name VARCHAR(150) NOT NULL COMMENT '知识名称',
  knowledge_type VARCHAR(50) NOT NULL COMMENT '知识类型：FAULT/DEFECT/OPTIMIZATION',
  knowledge_content TEXT NOT NULL COMMENT '知识内容',
  attachment_names TEXT NULL COMMENT '附件名称，逗号分隔',
  source_type VARCHAR(50) NOT NULL DEFAULT 'MANUAL' COMMENT '来源：MANUAL/RESULT_DEPOSIT',
  source_result_type VARCHAR(50) NULL COMMENT '来源结果类型',
  source_result_id BIGINT NULL COMMENT '来源结果ID',
  status VARCHAR(32) NOT NULL DEFAULT 'ENABLED' COMMENT '状态：ENABLED/DISABLED',
  version INT NOT NULL DEFAULT 1 COMMENT '版本',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_kb_code_deleted (knowledge_code, deleted),
  KEY idx_kb_type (knowledge_type),
  KEY idx_kb_status (status),
  KEY idx_kb_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI知识库';

CREATE TABLE IF NOT EXISTS kb_attachment (
  id BIGINT PRIMARY KEY,
  knowledge_id BIGINT NOT NULL COMMENT '所属知识ID',
  original_filename VARCHAR(255) NOT NULL COMMENT '原始文件名',
  stored_filename VARCHAR(255) NOT NULL COMMENT '服务器存储文件名',
  storage_path VARCHAR(500) NOT NULL COMMENT '相对存储路径',
  content_type VARCHAR(150) NULL COMMENT '文件内容类型',
  file_extension VARCHAR(20) NOT NULL COMMENT '文件扩展名',
  file_size BIGINT NOT NULL COMMENT '文件字节数',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_kb_attachment_knowledge_deleted (knowledge_id, deleted),
  KEY idx_kb_attachment_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI知识库附件';

CREATE TABLE IF NOT EXISTS fault_report (
  id BIGINT PRIMARY KEY,
  report_code VARCHAR(100) NOT NULL COMMENT '预警编码',
  task_id BIGINT NULL COMMENT '任务ID',
  execution_id BIGINT NULL COMMENT '执行记录ID',
  target_type VARCHAR(50) NOT NULL COMMENT '目标类型',
  target_id BIGINT NOT NULL COMMENT '目标ID',
  target_name_snapshot VARCHAR(150) NOT NULL COMMENT '目标名称快照',
  alert_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '告警时间',
  indicator_category VARCHAR(100) NULL COMMENT '指标类别',
  fault_type VARCHAR(100) NOT NULL COMMENT '故障类型',
  risk_level VARCHAR(32) NOT NULL DEFAULT 'MEDIUM' COMMENT '风险等级：LOW/MEDIUM/HIGH/CRITICAL/UNASSESSED',
  expected_start_time DATETIME NULL COMMENT '预计开始时间',
  expected_end_time DATETIME NULL COMMENT '预计结束时间',
  confidence DECIMAL(5,2) NULL COMMENT '置信度',
  forecast_description TEXT NULL COMMENT '预测说明',
  handle_suggestion TEXT NULL COMMENT '处理建议',
  trend_json MEDIUMTEXT NULL COMMENT '指标趋势JSON（支持AT完整1000点曲线）',
  model_code VARCHAR(100) NULL COMMENT '产生结果的模型编码',
  model_version VARCHAR(100) NULL COMMENT '产生结果的模型版本',
  anomaly_score DOUBLE NULL COMMENT 'AT最高异常分数',
  score_threshold DOUBLE NULL COMMENT 'AT异常分数阈值',
  process_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '处理状态：PENDING/CONFIRMED/FALSE_POSITIVE/CLOSED',
  handled_by BIGINT NULL COMMENT '处理人ID',
  handled_at DATETIME NULL COMMENT '处理时间',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_fault_report_code_deleted (report_code, deleted),
  KEY idx_fault_report_task (task_id),
  KEY idx_fault_report_target (target_type, target_id),
  KEY idx_fault_report_status (process_status),
  KEY idx_fault_report_time (alert_time),
  KEY idx_fault_report_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI故障预测结果';

CREATE TABLE IF NOT EXISTS defect_report (
  id BIGINT PRIMARY KEY,
  defect_code VARCHAR(100) NOT NULL COMMENT '缺陷编码',
  task_id BIGINT NULL COMMENT '任务ID',
  execution_id BIGINT NULL COMMENT '执行记录ID',
  task_name_snapshot VARCHAR(150) NULL COMMENT '任务名称快照',
  target_type VARCHAR(50) NOT NULL COMMENT '目标类型',
  target_id BIGINT NOT NULL COMMENT '目标ID',
  target_name_snapshot VARCHAR(150) NOT NULL COMMENT '目标名称快照',
  defect_type VARCHAR(100) NOT NULL COMMENT '缺陷类型',
  severity_level VARCHAR(32) NOT NULL DEFAULT 'MEDIUM' COMMENT '严重等级：LOW/MEDIUM/HIGH/CRITICAL',
  defect_problem VARCHAR(300) NOT NULL COMMENT '缺陷问题',
  defect_data TEXT NULL COMMENT '缺陷数据',
  defect_description TEXT NULL COMMENT '缺陷说明',
  repair_suggestion TEXT NULL COMMENT '修复建议',
  process_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '处理状态：PENDING/CONFIRMED/FALSE_POSITIVE/CLOSED',
  handled_by BIGINT NULL COMMENT '处理人ID',
  handled_at DATETIME NULL COMMENT '处理时间',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_defect_report_code_deleted (defect_code, deleted),
  KEY idx_defect_report_task (task_id),
  KEY idx_defect_report_target (target_type, target_id),
  KEY idx_defect_report_status (process_status),
  KEY idx_defect_report_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI缺陷检测结果';

CREATE TABLE IF NOT EXISTS opt_report (
  id BIGINT PRIMARY KEY,
  report_code VARCHAR(100) NOT NULL COMMENT '优化建议编码',
  task_id BIGINT NULL COMMENT '任务ID',
  execution_id BIGINT NULL COMMENT '执行记录ID',
  task_name_snapshot VARCHAR(150) NULL COMMENT '任务名称快照',
  target_type VARCHAR(50) NOT NULL COMMENT '目标类型',
  target_id BIGINT NOT NULL COMMENT '目标ID',
  target_name_snapshot VARCHAR(150) NOT NULL COMMENT '目标名称快照',
  optimization_type VARCHAR(100) NOT NULL COMMENT '优化类型',
  optimization_problem VARCHAR(300) NOT NULL COMMENT '性能问题',
  sql_text TEXT NULL COMMENT '问题SQL',
  sql_fingerprint VARCHAR(128) NULL COMMENT 'SQL指纹',
  execution_plan_json TEXT NULL COMMENT '执行计划JSON',
  slow_sql_metrics_json TEXT NULL COMMENT '慢SQL指标JSON',
  optimization_content TEXT NULL COMMENT '优化建议内容',
  confidence DECIMAL(5,2) NULL COMMENT '置信度',
  process_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '处理状态：PENDING/CONFIRMED/FALSE_POSITIVE/CLOSED',
  executed_sql TEXT NULL COMMENT '执行SQL',
  executed_by BIGINT NULL COMMENT '执行人ID',
  executed_at DATETIME NULL COMMENT '执行时间',
  execute_result TEXT NULL COMMENT '执行结果',
  before_metrics_json TEXT NULL COMMENT '优化前指标JSON',
  after_metrics_json TEXT NULL COMMENT '优化后指标JSON',
  capture_record_id BIGINT NULL COMMENT 'SQL采集快照ID',
  diagnosis_code VARCHAR(512) NULL COMMENT '规则诊断编码',
  evidence_json TEXT NULL COMMENT '规则证据JSON',
  candidate_sql TEXT NULL COMMENT '模型候选SQL',
  index_suggestion TEXT NULL COMMENT '索引建议',
  model_name_snapshot VARCHAR(150) NULL COMMENT '模型名称快照',
  model_version_snapshot VARCHAR(100) NULL COMMENT '模型版本快照',
  model_status VARCHAR(32) NULL COMMENT '模型状态：SUCCESS/SUCCESS_NO_CHANGE/FALLBACK_VALIDATION/SKIPPED/FAILED',
  model_output_json TEXT NULL COMMENT '模型原始输出JSON',
  verification_status VARCHAR(32) NOT NULL DEFAULT 'NOT_RUN' COMMENT '验证状态',
  handled_by BIGINT NULL COMMENT '处理人ID',
  handled_at DATETIME NULL COMMENT '处理时间',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_opt_report_code_deleted (report_code, deleted),
  KEY idx_opt_report_task (task_id),
  KEY idx_opt_report_target (target_type, target_id),
  KEY idx_opt_report_status (process_status),
  KEY idx_opt_report_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI性能优化建议';

CREATE TABLE IF NOT EXISTS opt_sql_sample (
  id BIGINT PRIMARY KEY,
  target_type VARCHAR(50) NOT NULL COMMENT '目标类型：DB_RESOURCE/BUSINESS_SYSTEM',
  target_id BIGINT NOT NULL COMMENT '目标ID',
  target_name_snapshot VARCHAR(150) NOT NULL COMMENT '目标名称快照',
  database_type VARCHAR(64) NOT NULL DEFAULT 'MYSQL',
  database_name VARCHAR(128) NULL,
  sql_text TEXT NOT NULL,
  sql_fingerprint VARCHAR(128) NOT NULL,
  avg_query_time_ms DECIMAL(12,2) NULL,
  max_query_time_ms DECIMAL(12,2) NULL,
  rows_examined BIGINT NULL,
  rows_sent BIGINT NULL,
  exec_count BIGINT NULL,
  explain_json TEXT NULL,
  schema_context_json TEXT NULL,
  optimization_context_json TEXT NULL COMMENT 'SQL优化业务初始条件JSON',
  source_type VARCHAR(32) NOT NULL DEFAULT 'SEEDED',
  sample_window_start DATETIME NULL,
  sample_window_end DATETIME NULL,
  enabled TINYINT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_opt_sample_target_enabled (target_type, target_id, enabled),
  KEY idx_opt_sample_fingerprint (sql_fingerprint),
  KEY idx_opt_sample_window (sample_window_start, sample_window_end),
  KEY idx_opt_sample_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='SQL性能优化采集样本';

CREATE TABLE IF NOT EXISTS opt_sql_capture_record (
  id BIGINT PRIMARY KEY,
  task_id BIGINT NOT NULL COMMENT 'AI任务ID',
  execution_id BIGINT NOT NULL COMMENT '任务执行ID',
  sample_id BIGINT NOT NULL COMMENT '样本ID',
  target_type VARCHAR(50) NOT NULL,
  target_id BIGINT NOT NULL,
  sql_text TEXT NOT NULL,
  sql_fingerprint VARCHAR(128) NOT NULL,
  avg_query_time_ms DECIMAL(12,2) NULL,
  max_query_time_ms DECIMAL(12,2) NULL,
  rows_examined BIGINT NULL,
  rows_sent BIGINT NULL,
  exec_count BIGINT NULL,
  explain_json TEXT NULL,
  schema_context_json TEXT NULL,
  optimization_context_json TEXT NULL COMMENT 'SQL优化业务初始条件快照JSON',
  collection_status VARCHAR(32) NOT NULL DEFAULT 'CAPTURED' COMMENT 'CAPTURED/FAILED',
  collected_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  error_message VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_opt_capture_execution_sample (execution_id, sample_id),
  KEY idx_opt_capture_execution (execution_id),
  KEY idx_opt_capture_task (task_id),
  KEY idx_opt_capture_status (collection_status),
  KEY idx_opt_capture_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='SQL性能优化执行采集快照';

CREATE TABLE IF NOT EXISTS result_status_log (
  id BIGINT PRIMARY KEY,
  result_type VARCHAR(50) NOT NULL COMMENT '结果类型：FAULT/DEFECT/OPTIMIZATION',
  result_id BIGINT NOT NULL COMMENT '结果ID',
  before_status VARCHAR(32) NULL COMMENT '变更前状态',
  after_status VARCHAR(32) NOT NULL COMMENT '变更后状态',
  operation_remark VARCHAR(500) NULL COMMENT '处理备注',
  operator_id BIGINT NULL COMMENT '操作人ID',
  operator_name_snapshot VARCHAR(100) NULL COMMENT '操作人姓名快照',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_result_status_target (result_type, result_id),
  KEY idx_result_status_operator (operator_id),
  KEY idx_result_status_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI结果状态流转日志';

CREATE TABLE IF NOT EXISTS report_export_log (
  id BIGINT PRIMARY KEY,
  report_type VARCHAR(50) NOT NULL COMMENT '导出类型：FAULT_REPORT/DEFECT_REPORT/OPT_REPORT/BUSINESS_DATA/DB_METRICS/DB_LOG',
  report_id BIGINT NOT NULL COMMENT '导出对象ID',
  file_name VARCHAR(255) NULL COMMENT '导出文件名',
  file_url VARCHAR(500) NULL COMMENT '导出文件地址，临时生成不落盘时为空',
  export_status VARCHAR(30) NOT NULL COMMENT '导出状态：SUCCESS/FAILED',
  failure_reason VARCHAR(500) NULL COMMENT '导出失败原因',
  exported_by BIGINT NOT NULL COMMENT '导出人ID',
  exported_at DATETIME NOT NULL COMMENT '导出时间',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_report_export_target_time (report_type, report_id, exported_at),
  KEY idx_report_export_operator (exported_by),
  KEY idx_report_export_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='报告与台账导出日志';

CREATE TABLE IF NOT EXISTS result_knowledge_ref (
  id BIGINT PRIMARY KEY,
  result_type VARCHAR(50) NOT NULL COMMENT '结果类型：FAULT/DEFECT/OPTIMIZATION',
  result_id BIGINT NOT NULL COMMENT '结果ID',
  knowledge_id BIGINT NOT NULL COMMENT '知识ID',
  ref_type VARCHAR(32) NOT NULL DEFAULT 'REFERENCED' COMMENT '关系类型：REFERENCED/DEPOSITED',
  relevance_score DECIMAL(5,2) NULL COMMENT '相关度',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  created_by BIGINT NULL,
  updated_by BIGINT NULL,
  deleted TINYINT NOT NULL DEFAULT 0,
  KEY idx_result_knowledge_result (result_type, result_id),
  KEY idx_result_knowledge_knowledge (knowledge_id),
  KEY idx_result_knowledge_deleted (deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI结果知识引用关系';

-- Spring Boot executes data.sql immediately after schema.sql and before ApplicationRunner.
-- Keep these migrations here so existing databases can load the seeded SQL context safely.
SET @opt_sample_context_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns
   WHERE table_schema = DATABASE() AND table_name = 'opt_sql_sample'
     AND column_name = 'optimization_context_json') = 0,
  'ALTER TABLE opt_sql_sample ADD COLUMN optimization_context_json TEXT NULL COMMENT ''SQL优化业务初始条件JSON''',
  'SELECT 1'
);
PREPARE opt_sample_context_stmt FROM @opt_sample_context_sql;
EXECUTE opt_sample_context_stmt;
DEALLOCATE PREPARE opt_sample_context_stmt;

SET @opt_capture_context_sql = IF(
  (SELECT COUNT(*) FROM information_schema.columns
   WHERE table_schema = DATABASE() AND table_name = 'opt_sql_capture_record'
     AND column_name = 'optimization_context_json') = 0,
  'ALTER TABLE opt_sql_capture_record ADD COLUMN optimization_context_json TEXT NULL COMMENT ''SQL优化业务初始条件快照JSON''',
  'SELECT 1'
);
PREPARE opt_capture_context_stmt FROM @opt_capture_context_sql;
EXECUTE opt_capture_context_stmt;
DEALLOCATE PREPARE opt_capture_context_stmt;
