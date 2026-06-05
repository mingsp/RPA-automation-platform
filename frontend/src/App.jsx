import React, { useCallback, useEffect, useState } from 'react'
import { Routes, Route, NavLink, useNavigate, useParams } from 'react-router-dom'
import {
  Activity,
  AlertCircle,
  AppWindow,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  ClipboardCheck,
  Clock,
  Database,
  Download,
  FileCheck2,
  FolderTree,
  History,
  HardDrive,
  LayoutDashboard,
  ListTree,
  MonitorCheck,
  Play,
  RefreshCw,
  Route as RouteIcon,
  Search,
  Send,
  Settings as SettingsIcon,
  ShieldAlert,
  TimerReset,
  Users,
} from 'lucide-react'

const ToastContext = React.createContext(() => {})

async function fetchJson(path, options) {
  const response = await fetch(path, options)
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`
    try {
      const payload = await response.json()
      message = payload.detail || payload.message || message
    } catch {
      // Keep the HTTP status text when the server did not return JSON.
    }
    throw new Error(message)
  }
  return response.json()
}

function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const addToast = useCallback((message, type = 'success') => {
    const id = Date.now()
    setToasts((items) => [...items, { id, message, type }])
    setTimeout(() => setToasts((items) => items.filter((item) => item.id !== id)), 3200)
  }, [])

  return (
    <ToastContext.Provider value={addToast}>
      {children}
      <div className="toast-container">
        {toasts.map((toast) => (
          <div key={toast.id} className="toast">
            {toast.type === 'success' ? <CheckCircle2 color="#10b981" /> : <AlertCircle color="#ef4444" />}
            {toast.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

function useToast() {
  return React.useContext(ToastContext)
}

function useApi(path, initialValue, options = {}) {
  const [data, setData] = useState(initialValue)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setLoading(true)
    setError(null)
    try {
      const payload = await fetchJson(path)
      setData(payload)
    } catch (err) {
      setError(err)
    } finally {
      if (!silent) setLoading(false)
    }
  }, [path])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load()
    if (!options.interval) return undefined
    const timer = setInterval(() => load({ silent: true }), options.interval)
    return () => clearInterval(timer)
  }, [load, options.interval])

  return { data, loading, error, reload: load }
}

function AppLayout() {
  return (
    <ToastProvider>
      <div className="app-container">
        <aside className="sidebar">
          <div className="sidebar-header">
            <AppWindow size={24} color="#60a5fa" />
            <span>SpanAI 自动化平台</span>
          </div>
          <nav className="sidebar-nav">
            <NavItem to="/" icon={<LayoutDashboard size={20} />} label="工作台" />
            <NavItem to="/apps" icon={<FolderTree size={20} />} label="自动化目录" />
            <NavItem to="/runs" icon={<ListTree size={20} />} label="执行记录" />
            <NavItem to="/evidence" icon={<Database size={20} />} label="证据中心" />
            <NavItem to="/workers" icon={<MonitorCheck size={20} />} label="执行电脑" />
            <NavItem to="/schedules" icon={<TimerReset size={20} />} label="调度中心" />
          </nav>
          <div className="sidebar-footer">
            <NavItem to="/settings" icon={<SettingsIcon size={20} />} label="系统管理" />
          </div>
        </aside>
        <main className="main-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/apps" element={<Apps />} />
            <Route path="/apps/:id" element={<AppDetail />} />
            <Route path="/runs" element={<Runs />} />
            <Route path="/runs/:id" element={<RunDetail />} />
            <Route path="/evidence" element={<EvidenceCenter />} />
            <Route path="/artifacts" element={<EvidenceCenter />} />
            <Route path="/workers" element={<Workers />} />
            <Route path="/schedules" element={<Schedules />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </main>
      </div>
    </ToastProvider>
  )
}

function NavItem({ to, icon, label }) {
  return (
    <NavLink to={to} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
      {icon}
      {label}
    </NavLink>
  )
}

function PageHeader({ title, subtitle, children }) {
  return (
    <header className="topbar">
      <div className="page-title">
        <strong>{title}</strong>
        {subtitle ? <span>{subtitle}</span> : null}
      </div>
      <div className="topbar-actions">
        {children}
        <div className="search-box">
          <Search size={16} color="#94a3b8" />
          <input type="text" placeholder="搜索任务、记录或文件" />
        </div>
      </div>
    </header>
  )
}

function Dashboard() {
  const navigate = useNavigate()
  const { data: overview, loading } = useApi('/api/overview', null)
  const { data: runData } = useApi('/api/runs', { items: [] }, { interval: 5000 })
  const { data: workerData } = useApi('/api/workers', { workers: [] }, { interval: 8000 })
  const { data: scheduleData } = useApi('/api/external-schedules', { status: null, matches: [] }, { interval: 15000 })
  const { data: moduleData } = useApi('/api/modules', { modules: [] })
  const metrics = overview?.headline_metrics || []
  const directories = overview?.automation_directories || []
  const recentRuns = (runData?.items || []).slice(0, 6)
  const workers = workerData?.workers || []
  const scheduleStatus = scheduleData?.status
  const modules = moduleData?.modules || []

  return (
    <>
      <PageHeader title="工作台" subtitle="查看业务自动化运行情况、文件交付和异常记录" />
      <div className="page-content">
        {loading ? <Skeleton height={118} /> : <MetricGrid metrics={metrics} />}

        <section className="card">
          <SectionTitle icon={<ClipboardCheck size={20} />} title="平台模块" action={<a className="text-link" href="/schedules">查看调度</a>} />
          <div className="module-grid">
            {modules.map((module) => (
              <button key={module.key} className="module-card" onClick={() => navigate(moduleRoute(module.key))}>
                <div className="module-card-head">
                  <strong>{module.name}</strong>
                  <StatusBadge status={module.maturity === '建设中' ? 'pending' : 'ready'} label={module.maturity} />
                </div>
                <span>{module.summary}</span>
                <small>{module.capabilities?.slice(0, 3).join(' / ')}</small>
              </button>
            ))}
          </div>
        </section>

        <section className="dashboard-grid">
          <div className="card">
            <SectionTitle icon={<FolderTree size={20} />} title="业务目录" />
            <div className="directory-summary">
              {directories.map((directory) => (
                <button key={directory.key} className="directory-tile" onClick={() => navigate(`/apps#${directory.key}`)}>
                  <div>
                    <strong>{directory.name}</strong>
                    <span>{directory.description}</span>
                  </div>
                  <div className="directory-count">
                    <b>{directory.automation_count}</b>
                    <small>任务</small>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="card">
            <SectionTitle icon={<Users size={20} />} title="执行电脑" />
            <div className="assurance-list">
              {workers.slice(0, 4).map((worker) => (
                <button className="worker-mini" key={worker.id} onClick={() => navigate('/workers')}>
                  <div>
                    <strong>{worker.name}</strong>
                    <span>{worker.owner} / {worker.task_count} 个任务 / {worker.login_environment}</span>
                  </div>
                  <StatusBadge status={worker.status} label={worker.status_label} />
                </button>
              ))}
            </div>
          </div>
        </section>

        <section className="dashboard-grid">
          <div className="card">
            <SectionTitle icon={<TimerReset size={20} />} title="历史定时来源" />
            <div className="schedule-source-card">
              <StatusBadge status={scheduleStatus?.status} label={scheduleStatus?.status_label || '待配置'} />
              <strong>{scheduleStatus?.message || '等待接入历史定时任务表'}</strong>
              <span>{(scheduleData?.matches || []).filter((item) => item.status === 'matched').length} 个任务已匹配原定时</span>
            </div>
          </div>
          <div className="card">
            <SectionTitle icon={<Activity size={20} />} title="运行保障" />
            <div className="assurance-list">
              <AssuranceItem label="可运行任务" value={overview?.metrics?.enabled_jobs ?? 0} />
              <AssuranceItem label="当前运行中" value={overview?.metrics?.running_runs ?? 0} />
              <AssuranceItem label="文件结果" value={overview?.metrics?.artifacts ?? 0} />
              <AssuranceItem label="并行处理能力" value={overview?.metrics?.max_parallel_runs ?? 0} />
            </div>
          </div>
        </section>

        <section className="card">
          <SectionTitle icon={<History size={20} />} title="最近执行记录" action={<a className="text-link" href="/runs">查看全部</a>} />
          <RunsTable runs={recentRuns} compact />
        </section>
      </div>
    </>
  )
}

function MetricGrid({ metrics }) {
  return (
    <div className="metric-grid">
      {metrics.slice(0, 6).map((metric) => (
        <div className="metric-card" key={metric.key}>
          <span className="title">{metric.label}</span>
          <span className="value">{metric.value}</span>
          <span className="helper">{metric.helper}</span>
        </div>
      ))}
    </div>
  )
}

function Apps() {
  const { data: overview, loading, reload } = useApi('/api/overview', null)
  const navigate = useNavigate()
  const toast = useToast()
  const directories = overview?.automation_directories || []

  const runJob = async (job) => {
    if (!job.runnable) {
      toast('任务暂不可运行', 'error')
      return
    }
    try {
      toast(`已提交：${job.name}`)
      const payload = await fetchJson(`/api/jobs/${job.id}/run`, { method: 'POST' })
      navigate(`/runs/${payload.run_id}`)
    } catch (err) {
      toast(err.message || '提交失败，请检查任务状态', 'error')
    }
  }

  return (
    <>
      <PageHeader title="自动化目录" subtitle="按业务目录、任务组和任务统一管理">
        <button className="btn btn-outline" onClick={reload}>
          <RefreshCw size={14} /> 刷新
        </button>
      </PageHeader>
      <div className="page-content">
        {loading ? (
          <Skeleton height={240} />
        ) : (
          <div className="directory-stack">
            {directories.map((directory) => (
              <article className="business-directory" id={directory.key} key={directory.key}>
                <header className="business-directory-head">
                  <div>
                    <span className="section-kicker">业务目录</span>
                    <h2>{directory.name}</h2>
                    <p>{directory.description}</p>
                  </div>
                  <StatusBadge status={directory.status} label={directory.status_label} />
                </header>
                <div className="directory-meta">
                  <span>{directory.folder_count} 个任务组</span>
                  <span>{directory.automation_count} 个自动化任务</span>
                  <span>{directory.enabled_count} 个可运行</span>
                </div>

                {directory.folders.length ? (
                  directory.folders.map((folder) => (
                    <section className="task-group" key={folder.key}>
                      <div className="task-group-head">
                        <div>
                          <span className="section-kicker">任务组</span>
                          <h3>{folder.name}</h3>
                          <p>{folder.description}</p>
                        </div>
                        <StatusBadge status={folder.status} label={folder.status_label} />
                      </div>
                      <div className="table-card">
                        <table className="table-container">
                          <thead>
                            <tr>
                              <th>任务</th>
                              <th>负责人</th>
                              <th>类型</th>
                              <th>执行电脑</th>
                              <th>运行安排</th>
                              <th>生产状态</th>
                              <th>最近结果</th>
                              <th>交付方式</th>
                              <th>操作</th>
                            </tr>
                          </thead>
                          <tbody>
                            {folder.jobs.map((job) => (
                              <tr key={job.id}>
                                <td>
                                  <button className="link-button" onClick={() => navigate(`/apps/${job.id}`)}>{job.name}</button>
                                  <span className="muted-line">{job.description}</span>
                                </td>
                                <td>{job.owner}</td>
                                <td>{job.task_type_label}</td>
                                <td>{job.default_worker}</td>
                                <td>{job.schedule}</td>
                                <td><StatusBadge status={job.production_status} label={job.production_status_label} /></td>
                                <td><StatusBadge status={job.latest_status} label={job.latest_status_label} /></td>
                                <td>{job.delivery}</td>
                                <td>
                                  <button className="btn btn-primary table-action" disabled={!job.runnable} onClick={() => runJob(job)}>
                                    <Play size={14} /> {job.control_only ? '派发' : '运行'}
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  ))
                ) : (
                  <EmptyState title="等待迁移任务接入" text="这个目录已经预留好，新增注册任务后会自动出现在这里。" />
                )}
              </article>
            ))}
          </div>
        )}
      </div>
    </>
  )
}

function AppDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { data, loading, reload } = useApi(`/api/jobs/${id}`, null)
  const job = data?.job
  const runs = data?.runs || []
  const businessSteps = data?.business_steps || []
  const profile = data?.business_profile
  const executionPolicy = data?.execution_policy
  const productionChecklist = data?.production_checklist || []
  const observability = data?.observability_contract || []
  const riskControls = data?.risk_controls || []
  const documentationLinks = data?.documentation_links || []
  const acceptanceCriteria = data?.acceptance_criteria || []
  const resourceLocks = data?.resource_locks || []
  const processFlow = data?.process_flow
  const flowMaintenance = data?.flow_maintenance

  const runJob = async () => {
    if (!job?.runnable) {
      toast('任务暂不可运行', 'error')
      return
    }
    try {
      const payload = await fetchJson(`/api/jobs/${id}/run`, { method: 'POST' })
      toast(`已提交：${job?.name || id}`)
      navigate(`/runs/${payload.run_id}`)
    } catch (err) {
      toast(err.message || '提交失败，请检查任务状态', 'error')
    }
  }

  return (
    <>
      <PageHeader title={job?.name || '任务详情'} subtitle={job ? `${job.domain} / ${job.folder_label}` : id}>
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 刷新</button>
        <button className="btn btn-primary" disabled={!job?.runnable} onClick={runJob}>
          <Play size={14} /> {job?.control_only ? '派发' : '运行'}
        </button>
      </PageHeader>
      <div className="page-content">
        {loading || !job ? (
          <Skeleton height={220} />
        ) : (
          <>
            <section className="detail-grid">
              <InfoCard icon={<FolderTree size={18} />} label="业务目录" value={job.domain} helper={job.folder_label} />
              <InfoCard icon={<Users size={18} />} label="负责人" value={job.owner} helper="业务侧确认与追溯" />
              <InfoCard icon={<Activity size={18} />} label="任务类型" value={job.task_type_label} helper={job.default_worker} />
              <InfoCard icon={<ShieldAlert size={18} />} label="生产状态" value={job.production_status_label} helper="上线状态与阻塞信息" status={job.production_status} />
              <InfoCard icon={<CalendarDays size={18} />} label="运行安排" value={job.schedule_label} helper="按业务规则自动执行" />
              <InfoCard icon={<Send size={18} />} label="交付方式" value={job.delivery_target_name || job.delivery} helper={deliveryHelper(job)} />
            </section>

            <section className="card task-brief">
              <SectionTitle icon={<ClipboardCheck size={20} />} title="任务档案" />
              <div className="task-brief-grid">
                <div className="task-goal">
                  <span>业务目标</span>
                  <strong>{profile?.goal || job.description || '暂无业务目标。'}</strong>
                </div>
                <KeyValueList items={profile?.task_identity || []} />
              </div>
            </section>

            <section className="split-grid">
              <div className="card">
                <SectionTitle icon={<RouteIcon size={20} />} title="输入来源" />
                <SimpleList items={profile?.input_channels || []} />
              </div>
              <div className="card">
                <SectionTitle icon={<FileCheck2 size={20} />} title="输出结果" />
                <SimpleList items={profile?.output_channels || []} />
              </div>
            </section>

            <section className="card">
              <SectionTitle icon={<HardDrive size={20} />} title="执行策略" />
              <div className="policy-grid">
                {Object.entries(executionPolicy || {}).map(([key, value]) => (
                  <div className="policy-item" key={key}>
                    <span>{policyLabel(key)}</span>
                    <strong>{value}</strong>
                  </div>
                ))}
              </div>
            </section>

            <section className="card">
              <SectionTitle icon={<TimerReset size={20} />} title="调度来源" />
              <div className="schedule-compare">
                <div>
                  <span>平台计划</span>
                  <strong>{job.schedule_label}</strong>
                </div>
                <div>
                  <span>历史原计划</span>
                  <strong>{job.external_schedule?.external_label || '待接入历史定时表'}</strong>
                </div>
                <StatusBadge status={job.external_schedule?.status} label={job.external_schedule?.status_label || '待配置'} />
              </div>
              <p className="body-copy">{job.external_schedule?.message || '后续会从历史定时任务表读取原计划，用于迁移核对和平台接管。'}</p>
            </section>

            <section className="card">
              <SectionTitle icon={<RouteIcon size={20} />} title="任务流程" action={<span className="section-note">{processFlow?.reading_order}</span>} />
              <ProcessFlowBoard flow={processFlow} fallbackSteps={businessSteps} />
            </section>

            <section className="card">
              <SectionTitle icon={<MonitorCheck size={20} />} title="流程维护" action={<span className="section-note">流程、进度、结果、异常集中查看</span>} />
              <FlowMaintainabilityPanel model={flowMaintenance} />
            </section>

            <section className="split-grid">
              <div className="card">
                <SectionTitle icon={<ClipboardCheck size={20} />} title="生产配置清单" />
                <Checklist items={productionChecklist} />
              </div>
              <div className="card">
                <SectionTitle icon={<Database size={20} />} title="证据要求" />
                <EvidenceRequirementList items={observability} />
              </div>
            </section>

            <section className="split-grid">
              <div className="card">
                <SectionTitle icon={<ShieldAlert size={20} />} title="风险控制" />
                <RiskList items={riskControls} />
              </div>
              <div className="card">
                <SectionTitle icon={<HardDrive size={20} />} title="资源锁" />
                <ResourceLockList items={resourceLocks} />
              </div>
            </section>

            <section className="split-grid">
              <div className="card">
                <SectionTitle icon={<FileCheck2 size={20} />} title="文档沉淀" />
                <DocumentList items={documentationLinks} />
              </div>
              <div className="card">
                <SectionTitle icon={<CheckCircle2 size={20} />} title="验收标准" />
                <SimpleList items={acceptanceCriteria} />
              </div>
            </section>

            <section className="card">
              <SectionTitle icon={<History size={20} />} title="近期执行记录" />
              <RunsTable runs={runs} compact />
            </section>
          </>
        )}
      </div>
    </>
  )
}

function Runs() {
  const { data, loading, reload } = useApi('/api/runs', { items: [] }, { interval: 5000 })
  const runs = data?.items || []

  return (
    <>
      <PageHeader title="执行记录" subtitle="追踪每次任务的业务周期、结果、文件和交付情况">
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 同步状态</button>
      </PageHeader>
      <div className="page-content">
        <section className="card">
          {loading ? <Skeleton height={180} /> : <RunsTable runs={runs} />}
        </section>
      </div>
    </>
  )
}

function RunDetail() {
  const { id } = useParams()
  const { data, loading, reload } = useApi(`/api/runs/${id}`, null, { interval: 5000 })
  const run = data?.run
  const item = data?.item
  const timeline = data?.timeline || []
  const businessSteps = data?.business_steps || []
  const artifacts = data?.artifacts || []
  const executionVisual = data?.execution_visual
  const logPreview = data?.log_preview || ''
  const flowMaintenance = data?.flow_maintenance
  const failureDiagnostic = data?.failure_diagnostic

  return (
    <>
      <PageHeader title={`执行 #${id}`} subtitle={item ? `${item.automation_name} / ${item.business_period}` : '运行详情'}>
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 刷新</button>
      </PageHeader>
      <div className="page-content">
        {loading || !run || !item ? (
          <Skeleton height={240} />
        ) : (
          <>
            <section className="detail-grid">
              <InfoCard icon={<Activity size={18} />} label="运行结果" value={item.status_label} helper={item.business_period} status={item.status} />
              <InfoCard icon={<FileCheck2 size={18} />} label="文件数量" value={String(item.output_count)} helper={item.delivery} />
              <InfoCard icon={<Clock size={18} />} label="开始时间" value={formatDate(item.started_at)} helper="自动记录" />
              <InfoCard icon={<CheckCircle2 size={18} />} label="结束时间" value={formatDate(item.finished_at)} helper={item.finished_at ? '已完成' : '处理中'} />
            </section>

            <section className="card execution-command-card">
              <SectionTitle icon={<Activity size={20} />} title="执行驾驶舱" action={<StatusBadge status={item.status} label={item.status_label} />} />
              <ExecutionCommandCenter visual={executionVisual} run={run} />
            </section>

            <section className="card">
              <SectionTitle icon={<RouteIcon size={20} />} title="执行过程可视化" action={<span className="section-note">展示当前运行节点、结果证据和异常位置</span>} />
              <ExecutionFlowBoard visual={executionVisual} fallbackSteps={businessSteps} />
            </section>

            <section className="card">
              <SectionTitle icon={<MonitorCheck size={20} />} title="流程维护" action={<span className="section-note">流程、进度、结果、异常统一查看</span>} />
              <FlowMaintainabilityPanel model={flowMaintenance} compact />
            </section>

            {failureDiagnostic?.has_failure ? (
              <section className="card warning-card">
                <SectionTitle icon={<ShieldAlert size={20} />} title="异常处理" />
                <FailureDiagnosticPanel diagnostic={failureDiagnostic} />
              </section>
            ) : null}

            <section className="card run-log-card">
              <SectionTitle
                icon={<ListTree size={20} />}
                title="运行日志"
                action={data?.log_download_url ? (
                  <a className="btn btn-outline" href={data.log_download_url}>
                    <Download size={14} /> 下载完整日志
                  </a>
                ) : (
                  <span className="section-note">暂无日志文件</span>
                )}
              />
              <RunLogPanel log={logPreview} />
            </section>

            <section className="split-grid">
              <div className="card">
                <SectionTitle icon={<ListTree size={20} />} title="系统进度" />
                <SystemTimeline timeline={timeline} />
              </div>
              <div className="card">
                <SectionTitle icon={<Database size={20} />} title="证据回传" />
                <EvidenceReturnPanel visual={executionVisual} run={run} artifacts={artifacts} />
              </div>
            </section>

            <section className="card">
              <SectionTitle icon={<Database size={20} />} title="文件结果" />
              {artifacts.length ? (
                <div className="file-list">
                  {artifacts.map((artifact) => (
                    <a className="file-row" key={artifact.index} href={artifact.download_url}>
                      <FileCheck2 size={18} />
                      <span>{artifact.name}</span>
                      <Download size={16} />
                    </a>
                  ))}
                </div>
              ) : (
                <EmptyState title="暂无文件结果" text="任务完成并产出文件后，会在这里显示下载入口。" />
              )}
            </section>

            {run.error ? (
              <section className="card warning-card">
                <SectionTitle icon={<ShieldAlert size={20} />} title="异常原因" />
                <p className="body-copy">{run.error}</p>
              </section>
            ) : null}
          </>
        )}
      </div>
    </>
  )
}

function RunLogPanel({ log }) {
  if (!log) {
    return <EmptyState title="暂无运行日志" text="任务开始执行后，平台会在这里显示最近日志。" />
  }
  return (
    <div className="run-log-panel">
      <pre>{log}</pre>
    </div>
  )
}

function FlowMaintainabilityPanel({ model, compact = false }) {
  const layers = model?.layers || []
  if (!layers.length) {
    return <EmptyState title="暂无维护信息" text="任务维护信息生成后，会在这里展示流程、进度、结果和异常处理。" />
  }
  return (
    <div className={compact ? 'flow-maintenance compact' : 'flow-maintenance'}>
      <div className="flow-maintenance-head">
        <div>
          <span>{model?.summary?.title || '任务流程维护'}</span>
          <strong>{model?.summary?.description || '用于提升任务长期维护和问题排查效率。'}</strong>
        </div>
        <div className="flow-maintenance-stats">
          <FlowSummaryItem label="流程节点" value={String(model?.summary?.step_count ?? 0)} />
          <FlowSummaryItem label="证据要求" value={String(model?.summary?.evidence_contract_count ?? 0)} />
        </div>
      </div>
      <div className="flow-layer-grid">
        {layers.map((layer) => (
          <article className="flow-layer-card" key={layer.key}>
            <div className="flow-layer-top">
              <StatusBadge status={layer.status} label={layer.status === 'ready' ? '已接入' : '待补齐'} />
              <strong>{layer.name}</strong>
            </div>
            <p>{layer.purpose}</p>
            <dl>
              <div>
                <dt>平台位置</dt>
                <dd>{layer.platform_view}</dd>
              </div>
              <div>
                <dt>维护价值</dt>
                <dd>{layer.maintenance_value}</dd>
              </div>
            </dl>
          </article>
        ))}
      </div>
    </div>
  )
}

function FailureDiagnosticPanel({ diagnostic }) {
  return (
    <div className="failure-diagnostic">
      <p className="body-copy">{diagnostic?.summary || '本次运行异常，请查看失败步骤和运行日志。'}</p>
      <div className="failure-grid">
        <DiagnosticStep label="失败步骤" step={diagnostic?.failed_step} fallback="未定位到具体步骤" />
        <DiagnosticStep label="最后成功步骤" step={diagnostic?.last_success_step} fallback="暂无成功步骤" />
      </div>
      <div className="failure-actions">
        <div>
          <span>建议处理</span>
          <strong>{diagnostic?.safe_next_action || '先查看运行日志，再决定是否重跑。'}</strong>
        </div>
        {diagnostic?.retry_risk ? (
          <div>
            <span>重跑风险</span>
            <strong>{diagnostic.retry_risk}</strong>
          </div>
        ) : null}
      </div>
      {diagnostic?.log_summary?.available ? (
        <div className="failure-log-summary">
          <span>日志摘要</span>
          <strong>{diagnostic.log_summary.summary}</strong>
          <ul>
            {(diagnostic.log_summary.lines || []).slice(0, 6).map((line, index) => (
              <li key={`${line}-${index}`}>{line}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {diagnostic?.error ? <small className="step-error">{diagnostic.error}</small> : null}
    </div>
  )
}

function DiagnosticStep({ label, step, fallback }) {
  return (
    <div className="diagnostic-step">
      <span>{label}</span>
      <strong>{step?.name || fallback}</strong>
      <small>{step?.summary || step?.evidence_summary || step?.status_label || ''}</small>
    </div>
  )
}

function EvidenceCenter() {
  const { data, loading, reload } = useApi('/api/evidence', { summary: {}, requirements: [], artifacts: [] })
  const artifacts = data?.artifacts || []
  const summary = data?.summary || {}
  const requirements = data?.requirements || []

  return (
    <>
      <PageHeader title="证据中心" subtitle="集中查看运行文件、结果清单、日志、推送结果和后续截图证据">
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 刷新</button>
      </PageHeader>
      <div className="page-content">
        <section className="detail-grid">
          <InfoCard icon={<FileCheck2 size={18} />} label="业务文件" value={String(summary.artifact_count ?? 0)} helper="已归档输出文件" />
          <InfoCard icon={<ClipboardCheck size={18} />} label="结果清单" value={String(summary.manifest_count ?? 0)} helper="运行结果清单" />
          <InfoCard icon={<ListTree size={18} />} label="日志记录" value={String(summary.log_count ?? 0)} helper="可下载执行日志" />
          <InfoCard icon={<ShieldAlert size={18} />} label="异常运行" value={String(summary.failed_runs ?? 0)} helper="需要处理的记录" status={summary.failed_runs ? 'failed' : 'success'} />
        </section>

        <section className="card">
          <SectionTitle icon={<Database size={20} />} title="证据覆盖要求" />
          <div className="evidence-grid">
            {requirements.map((item) => (
              <div className="evidence-card" key={item.key}>
                <div>
                  <strong>{item.name}</strong>
                  <span>{item.description}</span>
                </div>
                <StatusBadge status={item.coverage === '已接入' ? 'success' : 'pending'} label={item.coverage} />
              </div>
            ))}
          </div>
        </section>

        <section className="card">
          <SectionTitle icon={<FileCheck2 size={20} />} title="文件和运行证据" />
          {loading ? (
            <Skeleton height={180} />
          ) : artifacts.length ? (
            <table className="table-container">
              <thead>
                <tr>
                  <th>文件</th>
                  <th>自动化任务</th>
                  <th>业务周期</th>
                  <th>运行记录</th>
                  <th>结果</th>
                  <th>交付</th>
                  <th>下载</th>
                </tr>
              </thead>
              <tbody>
                {artifacts.map((artifact) => (
                  <tr key={`${artifact.run_id}-${artifact.artifact_index}`}>
                    <td>{artifact.name}</td>
                    <td>{artifact.automation_name}</td>
                    <td>{artifact.business_period}</td>
                    <td><a className="text-link" href={`/runs/${artifact.run_id}`}>#{artifact.run_id}</a></td>
                    <td><StatusBadge status={artifact.status} label={artifact.status_label} /></td>
                    <td>{artifact.delivery}</td>
                    <td>
                      <a className="icon-link" href={`/runs/${artifact.run_id}/artifacts/${artifact.artifact_index}/download`}>
                        <Download size={16} />
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <EmptyState title="暂无文件" text="财务或其他业务任务跑通后，最终文件会自动汇总到这里。" />
          )}
        </section>
      </div>
    </>
  )
}

function Workers() {
  const { data, loading, reload } = useApi('/api/workers', { summary: {}, workers: [] }, { interval: 8000 })
  const workers = data?.workers || []
  const summary = data?.summary || {}

  return (
    <>
      <PageHeader title="执行电脑中心" subtitle="按电脑、账号、资源锁和负责任务管理本地执行环境">
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 刷新</button>
      </PageHeader>
      <div className="page-content">
        <section className="detail-grid">
          <InfoCard icon={<MonitorCheck size={18} />} label="执行电脑" value={String(summary.worker_count ?? 0)} helper="已识别 Worker" />
          <InfoCard icon={<CheckCircle2 size={18} />} label="可用电脑" value={String(summary.ready_count ?? 0)} helper="当前可接任务" />
          <InfoCard icon={<Activity size={18} />} label="运行中" value={String(summary.running_count ?? 0)} helper="正在处理任务" />
          <InfoCard icon={<FolderTree size={18} />} label="绑定任务" value={String(summary.task_count ?? 0)} helper="默认归属任务" />
        </section>

        <div className="worker-board">
          {loading ? <Skeleton height={220} /> : workers.map((worker) => (
            <article className="worker-card" key={worker.id}>
              <header>
                <div>
                  <span>{worker.mode}</span>
                  <h3>{worker.name}</h3>
                  <p>{worker.owner} / {worker.login_environment}</p>
                </div>
                <StatusBadge status={worker.status} label={worker.status_label} />
              </header>
              <div className="worker-stats">
                <AssuranceItem label="负责任务" value={worker.task_count} />
                <AssuranceItem label="运行中" value={worker.running_count} />
                <AssuranceItem label="成功记录" value={worker.success_count} />
                <AssuranceItem label="异常记录" value={worker.failed_count} />
              </div>
              <div className="resource-tags">
                {worker.resource_tags.map((tag) => <span key={tag}>{tag}</span>)}
              </div>
              <div className="worker-task-list">
                {worker.jobs.map((job) => (
                  <a key={job.id} href={`/apps/${job.id}`}>
                    <strong>{job.name}</strong>
                    <span>{job.task_type_label} / {job.production_status_label}</span>
                  </a>
                ))}
              </div>
            </article>
          ))}
        </div>
      </div>
    </>
  )
}

function Schedules() {
  const { data, loading, reload } = useApi('/api/external-schedules', { status: {}, summary: {}, matches: [] }, { interval: 15000 })
  const status = data?.status || {}
  const summary = data?.summary || {}
  const matches = data?.matches || []

  return (
    <>
      <PageHeader title="调度中心" subtitle="对照平台计划和历史原定时，后续逐步接管生产调度">
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 刷新</button>
      </PageHeader>
      <div className="page-content">
        <section className="detail-grid">
          <InfoCard icon={<TimerReset size={18} />} label="调度来源" value={status.status_label || '待配置'} helper={status.message || '历史定时表只读接入'} status={status.status} />
          <InfoCard icon={<FolderTree size={18} />} label="平台任务" value={String(summary.total ?? 0)} helper="参与对照的任务" />
          <InfoCard icon={<CheckCircle2 size={18} />} label="一致" value={String(summary.matched ?? 0)} helper="平台计划与原计划一致" />
          <InfoCard icon={<ShieldAlert size={18} />} label="需确认" value={String((summary.different ?? 0) + (summary.unmatched ?? 0))} helper="未匹配或存在差异" status={(summary.different || summary.unmatched) ? 'pending' : 'success'} />
        </section>

        <section className="card">
          <SectionTitle icon={<TimerReset size={20} />} title="调度对照表" />
          {loading ? <Skeleton height={220} /> : (
            <table className="table-container">
              <thead>
                <tr>
                  <th>状态</th>
                  <th>平台计划</th>
                  <th>历史原计划</th>
                  <th>原任务</th>
                  <th>负责人</th>
                  <th>执行电脑</th>
                  <th>说明</th>
                </tr>
              </thead>
              <tbody>
                {matches.map((item, index) => (
                  <tr key={`${item.external_task_id || 'schedule'}-${index}`}>
                    <td><StatusBadge status={item.status} label={item.status_label} /></td>
                    <td>{item.platform_label}</td>
                    <td>{item.external_label}</td>
                    <td>{item.external_task_name || item.external_task_id || '未匹配'}</td>
                    <td>{item.owner || '未记录'}</td>
                    <td>{item.machine || '未记录'}</td>
                    <td>{item.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </>
  )
}

function Settings() {
  const toast = useToast()
  const { data: overview, reload: reloadOverview } = useApi('/api/overview', null)
  const { data: integrations } = useApi('/api/integrations', { integrations: [] })
  const { data: workersData } = useApi('/api/workers', { workers: [] }, { interval: 8000 })
  const { data: scheduleData } = useApi('/api/external-schedules', { status: null, matches: [] }, { interval: 15000 })
  const { reload: reloadEnvironment } = useApi('/api/environment', { browser: null })
  const { data: settingsData, reload: reloadSettings } = useApi('/api/settings', { delivery_targets: [], jobs: [], job_delivery_targets: {} })
  const [targetForm, setTargetForm] = useState({
    id: 'finance-test-dingtalk',
    name: '财务测试群',
    app_key: '',
    app_secret: '',
    chat_id: '',
    robot_code: '',
    open_conversation_id: '',
    enabled: true,
  })
  const [jobBinding, setJobBinding] = useState({ job_id: 'finance-weekly-export', target_id: 'finance-test-dingtalk' })
  const channels = integrations?.integrations || []

  const saveTarget = async () => {
    try {
      await fetchJson('/api/settings/delivery-targets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...targetForm, type: 'dingtalk' }),
      })
      toast('交付目标已保存')
      reloadSettings()
      reloadOverview()
    } catch {
      toast('交付目标保存失败', 'error')
    }
  }

  const saveJobBinding = async () => {
    try {
      await fetchJson('/api/settings/job-delivery', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(jobBinding),
      })
      toast('任务交付关系已保存')
      reloadSettings()
      reloadOverview()
    } catch {
      toast('任务交付关系保存失败', 'error')
    }
  }

  const clearRuns = async () => {
    try {
      const payload = await fetchJson('/api/settings/clear-runs', { method: 'POST' })
      toast(`已清空 ${payload.cleared} 条执行记录`)
      reloadOverview()
    } catch {
      toast('执行记录清空失败', 'error')
    }
  }

  const saveBrowserProfile = async () => {
    try {
      await fetchJson('/api/settings/browser-profile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode: 'automation' }),
      })
      toast('登录环境已保存为自动化专用浏览器')
      reloadSettings()
    } catch {
      toast('登录环境保存失败', 'error')
    }
  }

  return (
    <>
      <PageHeader title="系统管理" subtitle="查看交付通道、登录环境和平台运行能力">
        <button className="btn btn-outline" onClick={() => { reloadOverview(); reloadEnvironment() }}>
          <RefreshCw size={14} /> 刷新状态
        </button>
      </PageHeader>
      <div className="page-content">
        <div style={{display: 'flex', gap: 24, alignItems: 'flex-start'}}>

          <div style={{flex: 2, display: 'flex', flexDirection: 'column', gap: 24}}>
            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<Send size={20} />} title="交付目标配置" />
              </div>
              <div className="settings-body">
                <div className="form-grid">
                  <label>
                    <span>目标标识</span>
                    <input value={targetForm.id} onChange={(event) => setTargetForm({ ...targetForm, id: event.target.value })} />
                  </label>
                  <label>
                    <span>显示名称</span>
                    <input value={targetForm.name} onChange={(event) => setTargetForm({ ...targetForm, name: event.target.value })} />
                  </label>
                  <label>
                    <span>应用 Client ID</span>
                    <input value={targetForm.app_key} onChange={(event) => setTargetForm({ ...targetForm, app_key: event.target.value })} placeholder="用于文件上传和群消息发送" />
                  </label>
                  <label>
                    <span>应用密钥</span>
                    <input type="password" value={targetForm.app_secret} onChange={(event) => setTargetForm({ ...targetForm, app_secret: event.target.value })} placeholder="留空则保留已保存密钥" />
                  </label>
                  <label>
                    <span>群聊 chatId</span>
                    <input type="password" value={targetForm.chat_id} onChange={(event) => setTargetForm({ ...targetForm, chat_id: event.target.value })} placeholder="留空则保留已保存群聊" />
                  </label>
                  <label>
                    <span>机器人编码</span>
                    <input value={targetForm.robot_code} onChange={(event) => setTargetForm({ ...targetForm, robot_code: event.target.value })} placeholder="可选" />
                  </label>
                  <label className="wide-field">
                    <span>会话标识</span>
                    <input type="password" value={targetForm.open_conversation_id} onChange={(event) => setTargetForm({ ...targetForm, open_conversation_id: event.target.value })} placeholder="可选，留空则保留已保存会话" />
                  </label>
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-start', marginTop: 8 }}>
                  <button className="btn btn-primary" onClick={saveTarget}>保存交付目标</button>
                </div>
              </div>
            </div>

            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<FolderTree size={20} />} title="任务交付配置" />
              </div>
              <div className="settings-body">
                <div className="form-grid">
                  <label>
                    <span>自动化任务</span>
                    <select value={jobBinding.job_id} onChange={(event) => setJobBinding({ ...jobBinding, job_id: event.target.value })}>
                      {(settingsData?.jobs || []).map((job) => (
                        <option key={job.id} value={job.id}>{job.name}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>交付目标</span>
                    <select value={jobBinding.target_id} onChange={(event) => setJobBinding({ ...jobBinding, target_id: event.target.value })}>
                      <option value="">不自动交付</option>
                      {(settingsData?.delivery_targets || []).map((target) => (
                        <option key={target.id} value={target.id}>{target.name}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-start', marginTop: 8 }}>
                  <button className="btn btn-primary" onClick={saveJobBinding}>保存任务交付关系</button>
                </div>
              </div>
            </div>
          </div>

          <div style={{flex: 1, display: 'flex', flexDirection: 'column', gap: 24}}>

            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<Activity size={20} />} title="运行能力" />
              </div>
              <div className="settings-body">
                <div className="assurance-list">
                  <AssuranceItem label="自动化任务" value={overview?.metrics?.jobs ?? 0} />
                  <AssuranceItem label="可运行任务" value={overview?.metrics?.enabled_jobs ?? 0} />
                  <AssuranceItem label="并行处理能力" value={overview?.metrics?.max_parallel_runs ?? 0} />
                </div>
              </div>
            </div>

            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<Users size={20} />} title="Worker 归属" />
              </div>
              <div className="settings-body">
                <div className="channel-list">
                  {(workersData?.workers || []).map((worker) => (
                    <div className="channel-row" key={worker.id}>
                      <div>
                        <strong>{worker.name}</strong>
                        <span>{worker.owner} / {worker.task_count} 个任务 / {worker.running_count} 个运行中</span>
                      </div>
                      <StatusBadge status={worker.status} label={worker.status_label} />
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<TimerReset size={20} />} title="历史定时任务表" />
              </div>
              <div className="settings-body">
                <div className="channel-row">
                  <div>
                    <strong>{scheduleData?.status?.status_label || '待配置'}</strong>
                    <span>{scheduleData?.status?.message || '用于读取历史系统中的任务定时。真实连接信息只放本地或服务器私有配置。'}</span>
                  </div>
                  <StatusBadge status={scheduleData?.status?.status} label={scheduleData?.status?.status_label || '待配置'} />
                </div>
              </div>
            </div>

            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<Send size={20} />} title="交付通道" />
              </div>
              <div className="settings-body">
                <div className="channel-list">
                  {channels.map((channel) => (
                    <div className="channel-row" key={channel.key}>
                      <div>
                        <strong>{channel.name}</strong>
                        <span>{channel.summary}</span>
                      </div>
                      <StatusBadge status={channel.status} label={channel.status === 'configured' ? '已配置' : '待配置'} />
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="settings-card">
              <div className="settings-header">
                <SectionTitle icon={<ShieldAlert size={20} />} title="登录环境" />
              </div>
              <div className="settings-body">
                <div className="channel-row">
                  <div>
                    <strong>自动化专用浏览器</strong>
                    <span>系统会自动打开独立的自动化登录环境，财务三端账号登录一次后可长期复用。</span>
                  </div>
                  <StatusBadge status="success" label="专用环境" />
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-start', marginTop: 8 }}>
                  <button className="btn btn-outline" onClick={saveBrowserProfile}>保存为自动化登录环境</button>
                </div>
              </div>
            </div>

            <div className="settings-card settings-danger">
              <div className="settings-header">
                <SectionTitle icon={<ShieldAlert size={20} color="#ef4444" />} title="执行记录管理" />
              </div>
              <div className="settings-body">
                <p className="body-copy">清空后只移除平台执行记录，不会删除历史导出的业务文件。</p>
                <div style={{ display: 'flex', justifyContent: 'flex-start', marginTop: 8 }}>
                  <button className="btn btn-danger" onClick={clearRuns}>清空执行记录</button>
                </div>
              </div>
            </div>

          </div>
        </div>
      </div>
    </>
  )
}

function RunsTable({ runs, compact = false }) {
  const navigate = useNavigate()
  if (!runs.length) {
    return <EmptyState title="暂无执行记录" text="从自动化目录运行任务后，这里会出现完整记录。" />
  }
  return (
    <table className={`table-container ${compact ? 'compact-table' : ''}`}>
      <thead>
        <tr>
          <th>记录</th>
          <th>自动化任务</th>
          <th>业务周期</th>
          <th>结果</th>
          <th>文件</th>
          <th>交付</th>
          <th>详情</th>
        </tr>
      </thead>
      <tbody>
        {runs.map((run) => (
          <tr key={run.id}>
            <td>#{run.id}</td>
            <td>{run.automation_name}</td>
            <td>{run.business_period}</td>
            <td><StatusBadge status={run.status} label={run.status_label} /></td>
            <td>{run.output_count}</td>
            <td>{run.delivery}</td>
            <td>
              <button className="icon-link" onClick={() => navigate(`/runs/${run.id}`)} aria-label={`查看执行 ${run.id}`}>
                <ChevronRight size={16} />
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function ProcessFlowBoard({ flow, fallbackSteps = [] }) {
  const nodes = flow?.nodes?.length ? flow.nodes : fallbackSteps
  const lanes = flow?.lanes?.length ? flow.lanes : lanesFromSteps(nodes)
  if (!nodes.length) {
    return <EmptyState title="暂无任务流程" text="任务维护业务步骤后，会在这里形成可视化流程。" />
  }
  return (
    <div className="process-flow-shell">
      <div className="flow-summary-strip">
        <FlowSummaryItem label="流程节点" value={String(flow?.summary?.step_count ?? nodes.length)} />
        <FlowSummaryItem label="动作泳道" value={String(flow?.summary?.lane_count ?? lanes.length)} />
        <FlowSummaryItem label="任务类型" value={flow?.summary?.task_type_label || '自动化任务'} />
        <FlowSummaryItem label="默认执行" value={flow?.summary?.default_worker || '待分配'} />
      </div>
      <div className="flow-board">
        {lanes.map((lane) => {
          const laneNodes = nodes.filter((node) => (node.lane || 'script_action') === lane.key)
          if (!laneNodes.length) return null
          return (
            <div className="flow-lane" key={lane.key}>
              <div className="flow-lane-label">
                <strong>{lane.label}</strong>
                <span>{lane.description}</span>
              </div>
              <div className="flow-lane-track">
                {laneNodes.map((node) => (
                  <FlowNode key={node.key || node.name} node={node} mode="blueprint" />
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function ExecutionCommandCenter({ visual, run }) {
  const summary = visual?.summary || {}
  const current = visual?.current_step
  const progress = clampPercent(summary.progress_percent ?? (run?.status === 'success' ? 100 : 0))
  return (
    <div className="execution-command">
      <div className="execution-progress-card">
        <div className="progress-header">
          <span>执行进度</span>
          <strong>{progress}%</strong>
        </div>
        <div className="large-progress">
          <div style={{ width: `${progress}%` }} />
        </div>
        <p>{visual?.operator_message || '等待执行电脑上报任务状态。'}</p>
      </div>
      <div className="execution-current-card">
        <span>当前关注节点</span>
        <strong>{current?.name || '暂无节点'}</strong>
        <p>{current?.business_summary || current?.expected_result || current?.operator_hint || '运行中会显示当前节点、结果和异常原因。'}</p>
        {current?.error ? <small className="step-error">{current.error}</small> : null}
      </div>
      <div className="execution-kpi-grid">
        <FlowSummaryItem label="已完成" value={String(summary.success_count ?? 0)} status="success" />
        <FlowSummaryItem label="运行中" value={String(summary.running_count ?? 0)} status="running" />
        <FlowSummaryItem label="异常" value={String(summary.failed_count ?? 0)} status="failed" />
        <FlowSummaryItem label="待执行" value={String(summary.pending_count ?? 0)} status="queued" />
      </div>
    </div>
  )
}

function ExecutionFlowBoard({ visual, fallbackSteps = [] }) {
  const nodes = visual?.nodes?.length ? visual.nodes : fallbackSteps
  const lanes = visual?.lanes?.length ? visual.lanes : lanesFromSteps(nodes)
  if (!nodes.length) {
    return <EmptyState title="暂无执行步骤" text="任务开始运行并上报步骤后，会在这里展示动态过程。" />
  }
  return (
    <div className="process-flow-shell runtime-flow">
      <div className="flow-board">
        {lanes.map((lane) => {
          const laneNodes = nodes.filter((node) => (node.lane || 'script_action') === lane.key)
          if (!laneNodes.length) return null
          return (
            <div className="flow-lane" key={lane.key}>
              <div className="flow-lane-label">
                <strong>{lane.label}</strong>
                <span>{lane.description}</span>
              </div>
              <div className="flow-lane-track">
                {laneNodes.map((node) => (
                  <FlowNode key={node.key || node.name} node={node} mode="runtime" />
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function FlowNode({ node, mode }) {
  const status = node.status || 'pending'
  const statusLabel = node.status_label || (mode === 'runtime' ? '未开始' : node.stage || '流程节点')
  const summary = node.business_summary || node.description || node.expected_result || '等待执行。'
  const result = node.evidence_summary || runtimeResultLabel(node)
  return (
    <article className={`flow-node ${mode} ${status}`}>
      <div className="flow-node-top">
        <span className="flow-node-order">{node.order || '-'}</span>
        <StatusBadge status={status} label={statusLabel} />
      </div>
      <strong>{node.name}</strong>
      <p>{summary}</p>
      {result ? (
        <div className="flow-node-result">
          <span>结果</span>
          <strong>{result}</strong>
        </div>
      ) : null}
      {mode === 'runtime' ? (
        <div className="runtime-node-footer">
          <span>{node.started_at ? formatDate(node.started_at) : statusLabel}</span>
          <small>{node.duration_ms ? `${Math.round(node.duration_ms / 1000)} 秒` : node.stage || ''}</small>
        </div>
      ) : null}
      {node.error ? <small className="step-error">{node.error}</small> : null}
    </article>
  )
}

function runtimeResultLabel(node) {
  if (node.status === 'success') return '已完成'
  if (node.status === 'running' || node.status === 'queued') return '处理中'
  if (node.status === 'failed') return '失败，查看异常'
  return ''
}

function SystemTimeline({ timeline }) {
  return (
    <div className="timeline compact-timeline">
      {timeline.map((step) => (
        <div key={step.key} className={`timeline-step ${timelineStateClass(step.state)}`}>
          <div className="timeline-icon">{timelineIcon(step.state)}</div>
          <div className="timeline-label">{step.label}</div>
          <small>{step.timestamp ? formatDate(step.timestamp) : stateLabel(step.state)}</small>
        </div>
      ))}
    </div>
  )
}

function EvidenceReturnPanel({ visual, run, artifacts }) {
  const summary = visual?.summary || {}
  const rows = [
    { label: '步骤证据', value: `${summary.evidence_count ?? 0} 个节点`, ok: (summary.evidence_count ?? 0) > 0 },
    { label: '结果文件', value: `${artifacts.length} 个`, ok: artifacts.length > 0 },
    { label: '结果清单', value: summary.has_manifest || run?.manifest_path ? '已回传' : '未回传', ok: summary.has_manifest || run?.manifest_path },
    { label: '运行日志', value: summary.has_log || run?.log_file ? '已回传' : '未回传', ok: summary.has_log || run?.log_file },
  ]
  return (
    <div className="evidence-return-list">
      {rows.map((row) => (
        <div className="evidence-return-row" key={row.label}>
          <StatusBadge status={row.ok ? 'success' : 'pending'} label={row.ok ? '已具备' : '待回传'} />
          <div>
            <strong>{row.label}</strong>
            <span>{row.value}</span>
          </div>
        </div>
      ))}
    </div>
  )
}

function FlowSummaryItem({ label, value, status }) {
  return (
    <div className={`flow-summary-item ${status || ''}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function lanesFromSteps(steps) {
  const laneMap = new Map()
  steps.forEach((step) => {
    const key = step.lane || 'script_action'
    if (!laneMap.has(key)) {
      laneMap.set(key, {
        key,
        label: step.lane_label || laneLabel(key),
        description: '任务流程中的业务动作。',
      })
    }
  })
  return Array.from(laneMap.values())
}

function BusinessStepList({ steps, runtime = false }) {
  if (!steps.length) {
    return <EmptyState title="暂无业务步骤" text="任务接入 V2 后，会在这里展示可读的业务流程。" />
  }
  return (
    <div className="business-step-list">
      {steps.map((step) => (
        <div className="business-step-row" key={step.key || step.name}>
          <div className="step-order">{step.order || '-'}</div>
          <div className="step-body">
            <div className="step-title">
              <strong>{step.name}</strong>
              <StatusBadge status={step.status || 'pending'} label={step.status_label || (runtime ? '未开始' : '流程步骤')} />
            </div>
            <span>{step.business_summary || step.description || '等待任务运行时上报执行证据。'}</span>
            {step.error ? <small className="step-error">{step.error}</small> : null}
            {step.evidence && Object.keys(step.evidence).length ? (
              <small className="step-evidence">证据：{Object.keys(step.evidence).join('、')}</small>
            ) : null}
          </div>
          <div className="step-time">
            <span>{step.started_at ? formatDate(step.started_at) : '未开始'}</span>
            <small>{step.duration_ms ? `${Math.round(step.duration_ms / 1000)} 秒` : ''}</small>
          </div>
        </div>
      ))}
    </div>
  )
}

function KeyValueList({ items }) {
  return (
    <div className="key-value-list">
      {items.map((item) => (
        <div key={item.label}>
          <span>{item.label}</span>
          <strong>{item.value}</strong>
        </div>
      ))}
    </div>
  )
}

function SimpleList({ items }) {
  if (!items?.length) return <EmptyState title="暂无内容" text="任务补充配置后会显示在这里。" />
  return (
    <div className="simple-list">
      {items.map((item, index) => (
        <div className="simple-list-row" key={`${item}-${index}`}>
          <CheckCircle2 size={16} />
          <span>{item}</span>
        </div>
      ))}
    </div>
  )
}

function Checklist({ items }) {
  if (!items.length) return <EmptyState title="暂无清单" text="任务接入生产前需要维护上线清单。" />
  return (
    <div className="checklist">
      {items.map((item) => (
        <div className="checklist-row" key={item.key}>
          <StatusBadge status={item.status} label={item.status_label} />
          <div>
            <strong>{item.label}</strong>
            <span>{item.detail}</span>
          </div>
        </div>
      ))}
    </div>
  )
}

function EvidenceRequirementList({ items }) {
  if (!items.length) return <EmptyState title="暂无证据要求" text="任务接入后会根据类型生成证据要求。" />
  return (
    <div className="requirement-list">
      {items.map((item) => (
        <div key={item.key}>
          <strong>{item.name}</strong>
          <span>{item.description}</span>
        </div>
      ))}
    </div>
  )
}

function RiskList({ items }) {
  if (!items.length) return <EmptyState title="暂无风险" text="当前任务尚未沉淀风险控制项。" />
  return (
    <div className="risk-list">
      {items.map((item) => (
        <div className="risk-row" key={item.key}>
          <strong>{item.title}</strong>
          <span>{item.control}</span>
        </div>
      ))}
    </div>
  )
}

function ResourceLockList({ items }) {
  if (!items.length) return <EmptyState title="暂无资源锁" text="任务未声明共享资源。" />
  return (
    <div className="resource-lock-list">
      {items.map((item) => (
        <div className="resource-lock-row" key={item.name}>
          <span>{item.type}</span>
          <strong>{item.name}</strong>
          <small>{item.description}</small>
        </div>
      ))}
    </div>
  )
}

function DocumentList({ items }) {
  if (!items.length) return <EmptyState title="暂无文档" text="任务迁移完成后需要补齐 README、Skill 和踩坑记录。" />
  return (
    <div className="document-list">
      {items.map((item) => (
        <div className="document-row" key={item.label}>
          <div>
            <strong>{item.label}</strong>
            <span>{item.path}</span>
          </div>
          <StatusBadge status="pending" label={item.status} />
        </div>
      ))}
    </div>
  )
}

function SectionTitle({ icon, title, action }) {
  return (
    <div className="section-title">
      <h3>{icon}{title}</h3>
      {action}
    </div>
  )
}

function InfoCard({ icon, label, value, helper, status }) {
  return (
    <div className="info-card">
      <div className={`info-icon ${status || ''}`}>{icon}</div>
      <span>{label}</span>
      <strong>{value || '未记录'}</strong>
      <small>{helper}</small>
    </div>
  )
}

function AssuranceItem({ label, value }) {
  return (
    <div className="assurance-item">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function StatusBadge({ status, label }) {
  return <span className={`badge ${statusClass(status)}`}>{label || status || '未记录'}</span>
}

function deliveryHelper(job) {
  if (job?.production_status === 'manual_guard') return '生产执行前需负责人现场确认'
  if (job?.delivery_target_configured) return '成功后按任务交付方式自动处理'
  return '需要在系统管理中配置'
}

function EmptyState({ title, text }) {
  return (
    <div className="empty-state">
      <strong>{title}</strong>
      <span>{text}</span>
    </div>
  )
}

function Skeleton({ height }) {
  return <div className="skeleton" style={{ height }} />
}

function statusClass(status = '') {
  const value = String(status).toLowerCase()
  if (['success', 'ready', 'configured', 'matched', 'production_ready', 'scheduled', 'platform_verified'].includes(value)) return 'success'
  if (['failed', 'error', 'blocked', 'dependency_missing'].includes(value)) return 'error'
  if (['queued', 'pending', 'not_configured', 'none', 'draft', 'local_verified', 'manual_guard', 'unmatched', 'different', 'disabled'].includes(value)) return 'queued'
  if (['running'].includes(value)) return 'running'
  return 'queued'
}

function timelineStateClass(state = '') {
  if (state === 'done') return 'completed'
  if (state === 'failed') return 'failed'
  if (state === 'waiting') return 'active'
  return 'pending'
}

function timelineIcon(state) {
  if (state === 'done') return <CheckCircle2 size={16} />
  if (state === 'failed') return <AlertCircle size={16} />
  if (state === 'waiting') return <RefreshCw size={14} className="spin" />
  return <Clock size={16} />
}

function stateLabel(state) {
  return { done: '已完成', failed: '异常', waiting: '处理中', empty: '未开始' }[state] || state
}

function policyLabel(key) {
  return {
    trigger_mode: '触发方式',
    default_worker: '默认执行电脑',
    parallel_policy: '并行策略',
    login_environment: '登录环境',
    retry_policy: '重试策略',
    artifact_policy: '证据策略',
  }[key] || key
}

function moduleRoute(key) {
  return {
    catalog: '/apps',
    execution: '/runs',
    evidence: '/evidence',
    worker: '/workers',
    schedule: '/schedules',
    configuration: '/settings',
  }[key] || '/'
}

function formatDate(value) {
  if (!value) return '未记录'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

function clampPercent(value) {
  const number = Number(value)
  if (Number.isNaN(number)) return 0
  return Math.max(0, Math.min(100, number))
}

function evidenceKeys(evidence) {
  if (!evidence || typeof evidence !== 'object') return ''
  return Object.keys(evidence).length ? Object.keys(evidence).join('、') : ''
}

function laneLabel(key) {
  return {
    page_action: '页面操作',
    wait_download: '等待与下载',
    script_action: '脚本动作',
    data_fetch: '获取数据',
    data_processing: '整理数据',
    database_write: '写入结果',
    delivery: '结果交付',
  }[key] || key
}

export default function App() {
  return <AppLayout />
}
