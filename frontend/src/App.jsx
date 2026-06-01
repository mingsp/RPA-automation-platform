import React, { useCallback, useEffect, useState } from 'react'
import { Routes, Route, NavLink, useNavigate, useParams } from 'react-router-dom'
import {
  Activity,
  AlertCircle,
  AppWindow,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  Clock,
  Database,
  Download,
  FileCheck2,
  FolderTree,
  History,
  LayoutDashboard,
  ListTree,
  Play,
  RefreshCw,
  Search,
  Send,
  Settings as SettingsIcon,
  ShieldAlert,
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
            <NavItem to="/artifacts" icon={<Database size={20} />} label="文件交付" />
          </nav>
          <div className="sidebar-footer">
            <NavItem to="/settings" icon={<SettingsIcon size={20} />} label="系统管理" />
          </div>
        </aside>
        <main className="main-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/apps" element={<Apps />} />
            <Route path="/apps/:id" element={<AppDetail />} />
            <Route path="/runs" element={<Runs />} />
            <Route path="/runs/:id" element={<RunDetail />} />
            <Route path="/artifacts" element={<Artifacts />} />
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
  const { data: overview, loading } = useApi('/api/overview', null)
  const { data: runData } = useApi('/api/runs', { items: [] }, { interval: 5000 })
  const metrics = overview?.headline_metrics || []
  const directories = overview?.automation_directories || []
  const recentRuns = (runData?.items || []).slice(0, 6)

  return (
    <>
      <PageHeader title="工作台" subtitle="查看业务自动化运行情况、文件交付和异常记录" />
      <div className="page-content">
        {loading ? <Skeleton height={118} /> : <MetricGrid metrics={metrics} />}

        <section className="dashboard-grid">
          <div className="card">
            <SectionTitle icon={<FolderTree size={20} />} title="业务目录" />
            <div className="directory-summary">
              {directories.map((directory) => (
                <button key={directory.key} className="directory-tile" onClick={() => window.history.pushState(null, '', `/apps#${directory.key}`)}>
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
                              <th>运行安排</th>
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
                                <td>{job.schedule}</td>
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
              <InfoCard icon={<Users size={18} />} label="负责人" value={job.owner} helper="业务侧确认与复盘" />
              <InfoCard icon={<CalendarDays size={18} />} label="运行安排" value={job.schedule_label} helper="按业务规则自动执行" />
              <InfoCard icon={<Send size={18} />} label="文件交付" value={job.delivery_target_name || job.delivery} helper={job.delivery_target_configured ? '成功后自动交付' : '需要在系统管理中配置'} />
            </section>

            <section className="card">
              <SectionTitle icon={<FileCheck2 size={20} />} title="任务说明" />
              <p className="body-copy">{job.description || '暂无任务说明。'}</p>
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
  const artifacts = data?.artifacts || []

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

            <section className="card">
              <SectionTitle icon={<ListTree size={20} />} title="处理进度" />
              <div className="timeline">
                {timeline.map((step) => (
                  <div key={step.key} className={`timeline-step ${timelineStateClass(step.state)}`}>
                    <div className="timeline-icon">{timelineIcon(step.state)}</div>
                    <div className="timeline-label">{step.label}</div>
                    <small>{step.timestamp ? formatDate(step.timestamp) : stateLabel(step.state)}</small>
                  </div>
                ))}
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

function Artifacts() {
  const { data, loading, reload } = useApi('/api/artifacts', { artifacts: [] })
  const artifacts = data?.artifacts || []

  return (
    <>
      <PageHeader title="文件交付" subtitle="集中查看每次任务产出的最终业务文件">
        <button className="btn btn-outline" onClick={reload}><RefreshCw size={14} /> 刷新</button>
      </PageHeader>
      <div className="page-content">
        <section className="card">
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

function Settings() {
  const toast = useToast()
  const { data: overview, reload: reloadOverview } = useApi('/api/overview', null)
  const { data: integrations } = useApi('/api/integrations', { integrations: [] })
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
  if (['success', 'ready', 'configured'].includes(value)) return 'success'
  if (['failed', 'error'].includes(value)) return 'error'
  if (['queued', 'pending', 'not_configured', 'none'].includes(value)) return 'queued'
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

function formatDate(value) {
  if (!value) return '未记录'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

export default function App() {
  return <AppLayout />
}
