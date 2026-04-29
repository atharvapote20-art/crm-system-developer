import { useEffect, useMemo, useState } from "react";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

const promptPresets = [
  "Build a CRM with login, contacts, dashboard, role-based access, and premium plan with payments. Admins can see analytics.",
  "Create a B2B CRM with accounts, deals pipeline, tasks, manager role, and automation rules for follow-ups.",
  "Design a small-team CRM with contacts, notes, reminders, subscription tiers, and an admin analytics page."
];

export function App() {
  const [prompt, setPrompt] = useState(promptPresets[0]);
  const [allowAssumptions, setAllowAssumptions] = useState(false);
  const [result, setResult] = useState(null);
  const [editableConfig, setEditableConfig] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");
  const [newFeature, setNewFeature] = useState("");
  const [newPage, setNewPage] = useState("");
  const [demoPage, setDemoPage] = useState("");
  const [planMode, setPlanMode] = useState(true);
  const [buildPlan, setBuildPlan] = useState([]);
  const [timeline, setTimeline] = useState([]);
  const [refineInput, setRefineInput] = useState("");
  const [chatMessages, setChatMessages] = useState([
    { role: "assistant", text: "Describe your CRM idea. I will plan it, build it, and render a live preview." }
  ]);

  const [authToken, setAuthToken] = useState(() => localStorage.getItem("crm_token") ?? "");
  const [authUser, setAuthUser] = useState(() => {
    try {
      const raw = localStorage.getItem("crm_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });

  const [runtimeId, setRuntimeId] = useState(() => localStorage.getItem("crm_runtime_id") ?? "");
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [pageData, setPageData] = useState({});
  const [pageLoading, setPageLoading] = useState(false);
  const [roleChoice, setRoleChoice] = useState("admin");
  const [planChoice, setPlanChoice] = useState("free");

  const status = useMemo(() => {
    if (loading) return "Generating structured config...";
    if (error) return "Generation failed. Check response details.";
    if (result) return "Config generated successfully.";
    return "Ready to generate.";
  }, [loading, error, result]);

  const authHeaders = useMemo(() => {
    if (!authToken) return {};
    return { Authorization: `Bearer ${authToken}` };
  }, [authToken]);

  const saveAuth = (token, user) => {
    setAuthToken(token);
    setAuthUser(user);
    localStorage.setItem("crm_token", token);
    localStorage.setItem("crm_user", JSON.stringify(user));
  };

  const logout = () => {
    setAuthToken("");
    setAuthUser(null);
    localStorage.removeItem("crm_token");
    localStorage.removeItem("crm_user");
    setRuntimeId("");
    setPageData({});
    localStorage.removeItem("crm_runtime_id");
  };

  const loginDemo = async () => {
    setError("");
    try {
      const res = await fetch(`${API_BASE}/auth/demo-login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role: roleChoice, plan: planChoice })
      });
      const data = await res.json();
      if (!res.ok) {
        setError(JSON.stringify(data, null, 2));
        return;
      }
      saveAuth(data.token, data.user);
    } catch (e) {
      setError(String(e));
    }
  };

  const startRuntime = async (generatedConfig) => {
    if (!authToken) return;
    try {
      const res = await fetch(`${API_BASE}/runtime/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders },
        body: JSON.stringify({ config: generatedConfig })
      });
      const data = await res.json();
      if (!res.ok) {
        setError(JSON.stringify(data, null, 2));
        return;
      }
      setRuntimeId(data.runtime_id);
      localStorage.setItem("crm_runtime_id", data.runtime_id);
    } catch (e) {
      setError(String(e));
    }
  };

  const fetchRuntimePage = async (pageName) => {
    if (!runtimeId || !authToken || !pageName) return;
    setPageLoading(true);
    try {
      const res = await fetch(`${API_BASE}/runtime/page/${runtimeId}/${encodeURIComponent(pageName)}`, {
        method: "GET",
        headers: { ...authHeaders }
      });
      const data = await res.json();
      if (!res.ok) {
        if (res.status === 404) {
          // Runtime session no longer exists (backend restart). Re-start it.
          setRuntimeId("");
          localStorage.removeItem("crm_runtime_id");
          setPageData({});
          if (config) {
            await startRuntime(config);
          }
          return;
        }
        if (res.status === 401) {
          setError("Session expired. Please login again.");
          logout();
          return;
        }
        setError(JSON.stringify(data, null, 2));
        setPageData((prev) => ({ ...prev, [pageName]: { locked: true } }));
        return;
      }
      setPageData((prev) => ({ ...prev, [pageName]: data }));
    } catch (e) {
      setError(String(e));
    } finally {
      setPageLoading(false);
    }
  };

  const onGenerate = async () => {
    const userPrompt = prompt.trim();
    if (!userPrompt) return;
    setChatMessages((prev) => [...prev, { role: "user", text: userPrompt }]);
    const nextTimeline = [{ step: "Input received", state: "done" }];
    setTimeline(nextTimeline);
    setLoading(true);
    setError("");
    setResult(null);
    try {
      if (planMode) {
        const generatedPlan = generatePlan(prompt);
        setBuildPlan(generatedPlan);
        setChatMessages((prev) => [
          ...prev,
          { role: "assistant", text: `Plan ready with ${generatedPlan.length} build steps.` }
        ]);
        nextTimeline.push({ step: "Plan prepared", state: "done" });
      } else {
        setBuildPlan([]);
      }
      nextTimeline.push({ step: "Generating architecture", state: "running" });
      setTimeline([...nextTimeline]);
      const res = await fetch(`${API_BASE}/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, allow_assumptions: allowAssumptions })
      });
      const data = await res.json();
      if (!res.ok) {
        setError(JSON.stringify(data, null, 2));
        setChatMessages((prev) => [...prev, { role: "assistant", text: "Build failed. I added details in Errors tab." }]);
        nextTimeline.push({ step: "Build blocked", state: "failed" });
      } else {
        setResult(data);
        setEditableConfig(JSON.parse(JSON.stringify(data?.config ?? data)));
        setActiveTab("overview");
        const generated = data?.config ?? data;
        const hasDashboard = generated?.ui_schema?.pages?.some((p) => p.name === "dashboard_home");
        if (hasDashboard) setDemoPage("dashboard_home");
        if (authToken) {
          // Start realtime runtime for dashboard/page data.
          startRuntime(generated);
        } else {
          setRuntimeId("");
          localStorage.removeItem("crm_runtime_id");
          setPageData({});
        }
        const pageCount = generated?.ui_schema?.pages?.length ?? 0;
        const endpointCount = generated?.api_schema?.endpoints?.length ?? 0;
        setChatMessages((prev) => [
          ...prev,
          { role: "assistant", text: `Build complete. Generated ${pageCount} pages and ${endpointCount} API endpoints.` }
        ]);
        nextTimeline.push({ step: "Config generated", state: "done" });
        nextTimeline.push({ step: "Preview ready", state: "done" });
      }
    } catch (e) {
      setError(String(e));
      setChatMessages((prev) => [...prev, { role: "assistant", text: "Network error while building. Try again." }]);
      nextTimeline.push({ step: "Network error", state: "failed" });
    } finally {
      setTimeline([...nextTimeline]);
      setLoading(false);
    }
  };

  const currentOutput = editableConfig ?? result?.config ?? result;

  const copyJson = async () => {
    if (!currentOutput) return;
    await navigator.clipboard.writeText(JSON.stringify(currentOutput, null, 2));
  };

  const downloadJson = () => {
    if (!currentOutput) return;
    const blob = new Blob([JSON.stringify(currentOutput, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "crm-config.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const config = currentOutput;
  const configRoles = config?.auth_rules?.roles ? Object.keys(config.auth_rules.roles) : [];
  const roleOptions = configRoles.length > 0 ? configRoles : ["admin", "manager", "sales_rep", "support"];
  const metrics = config
    ? {
        entities: config.db_schema.tables.length,
        endpoints: config.api_schema.endpoints.length,
        pages: config.ui_schema.pages.length,
        roles: Object.keys(config.auth_rules.roles).length
      }
    : null;

  const selectedDemoPage =
    config?.ui_schema?.pages?.find((p) => p.name === demoPage) ?? config?.ui_schema?.pages?.[0] ?? null;

  useEffect(() => {
    if (configRoles.length === 0) return;
    if (!roleOptions.includes(roleChoice)) setRoleChoice(configRoles[0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [configRoles.join(","), roleChoice]);

  const pageToEntity = (pageName) => {
    if (pageName === "dashboard_home") return "dashboard_widgets";
    if (pageName?.endsWith("_list")) return pageName.replace("_list", "");
    return pageName;
  };

  const displayPageLabel = (pageName) => {
    if (!pageName) return "";
    if (pageName === "dashboard_home") return "Dashboard";
    if (pageName.endsWith("_list")) {
      return pageName
        .replace(/_list$/, "")
        .replace(/_/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase());
    }
    return pageName.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  };

  const canReadEntity = (entity) => {
    if (!config || !authUser?.role) return false;
    const perms = config?.auth_rules?.roles?.[authUser.role] ?? [];
    if (perms.includes("*")) return true;
    return perms.includes(`${entity}:read`);
  };

  const canReadPage = (pageName) => {
    const entity = pageToEntity(pageName);
    return canReadEntity(entity);
  };

  const runtimePage = selectedDemoPage?.name ? pageData[selectedDemoPage.name] : null;
  const listFields = (runtimePage?.fields ?? selectedDemoPage?.fields ?? []).slice(0, 8);
  const currentPageLabel = displayPageLabel(selectedDemoPage?.name ?? "dashboard_home");

  useEffect(() => {
    if (!authToken || !config) return;
    if (runtimeId) return; // already started
    // Start realtime runtime after login (or after page refresh).
    startRuntime(config);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authToken, config]);

  useEffect(() => {
    if (!runtimeId || !authToken || !selectedDemoPage?.name) return;
    fetchRuntimePage(selectedDemoPage.name);

    if (!autoRefresh) return;
    const id = setInterval(() => fetchRuntimePage(selectedDemoPage.name), 10000);
    return () => clearInterval(id);
  }, [runtimeId, authToken, selectedDemoPage?.name, autoRefresh]);

  const renderMiniLineChart = (chart) => {
    const labels = chart?.labels ?? [];
    const values = chart?.values ?? [];
    if (!values.length) return <div className="muted">No chart data</div>;

    const w = 360;
    const h = 150;
    const pad = 10;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = Math.max(1, max - min);

    const points = values
      .map((v, idx) => {
        const x = pad + (idx * (w - pad * 2)) / (values.length - 1 || 1);
        const y = pad + (h - pad * 2) * (1 - (v - min) / span);
        return `${x.toFixed(2)},${y.toFixed(2)}`;
      })
      .join(" ");

    const last = values[values.length - 1];

    return (
      <div className="chart-wrap">
        <div className="chart-meta">
          <span className="muted">Latest</span>
          <strong>{last}</strong>
        </div>
        <svg width="100%" viewBox={`0 0 ${w} ${h}`} className="mini-chart" role="img" aria-label="Dashboard chart">
          <polyline points={points} fill="none" stroke="#2563eb" strokeWidth="2" />
        </svg>
        <div className="chart-legend">
          <span className="muted">{labels[0] ?? "Start"}</span>
          <span className="muted">{labels[labels.length - 1] ?? "Now"}</span>
        </div>
      </div>
    );
  };

  const applyRefinement = () => {
    if (!refineInput.trim()) return;
    setPrompt((prev) => `${prev} ${refineInput.trim()}`);
    setChatMessages((prev) => [...prev, { role: "assistant", text: `Refinement added: ${refineInput.trim()}` }]);
    setRefineInput("");
  };

  const renderOverview = () => {
    if (!config) {
      return <p className="muted">Generated output will appear here as a visual demo.</p>;
    }

    return (
      <div className="demo-view">
        <section className="demo-section">
          <h3>Product Snapshot</h3>
          <div className="pill-row">
            {config.intent_ir.features.map((f) => (
              <span key={f} className="pill">{f}</span>
            ))}
            {config.intent_ir.features.length === 0 && <span className="muted">No explicit features detected</span>}
          </div>
        </section>

        <section className="demo-section">
          <h3>UI Pages (Mini Website Preview)</h3>
          <div className="page-grid">
            {config.ui_schema.pages.map((p) => (
              <article key={p.name} className="page-card">
                <strong>{p.name}</strong>
                <p>Components: {p.components.join(", ")}</p>
                <div className="pill-row">
                  {p.fields.slice(0, 5).map((field) => (
                    <span key={field} className="pill soft">{field}</span>
                  ))}
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="demo-section">
          <h3>API Endpoints</h3>
          <div className="endpoint-list">
            {config.api_schema.endpoints.map((e, idx) => (
              <div key={`${e.path}-${e.method}-${idx}`} className="endpoint-row">
                <span className="method">{e.method}</span>
                <code>{e.path}</code>
                <span className="permission">{e.permission}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="demo-section">
          <h3>Roles & Access</h3>
          <div className="role-grid">
            {Object.entries(config.auth_rules.roles).map(([role, perms]) => (
              <div key={role} className="role-card">
                <strong>{role}</strong>
                <p>{Array.isArray(perms) ? perms.join(", ") : ""}</p>
              </div>
            ))}
          </div>
        </section>
      </div>
    );
  };

  const generatePlan = (value) => {
    const text = value.toLowerCase();
    const plan = ["Parse intent into modules and constraints"];
    if (text.includes("dashboard") || text.includes("analytics")) {
      plan.push("Design dashboard widgets and KPI data flow");
    }
    if (text.includes("payment") || text.includes("subscription") || text.includes("premium")) {
      plan.push("Add billing entities and premium feature gates");
    }
    if (text.includes("role") || text.includes("admin") || text.includes("manager")) {
      plan.push("Generate role-permission matrix and access policies");
    }
    plan.push("Assemble UI/API/DB/Auth/Business schemas");
    plan.push("Run validation, repair, and execution checks");
    return plan;
  };

  const addFeature = () => {
    const feature = newFeature.trim().toLowerCase();
    if (!feature || !config) return;
    const nextFeatures = Array.from(new Set([...(config.intent_ir.features ?? []), feature]));
    setEditableConfig({
      ...config,
      intent_ir: { ...config.intent_ir, features: nextFeatures }
    });
    setNewFeature("");
  };

  const removeFeature = (feature) => {
    if (!config) return;
    setEditableConfig({
      ...config,
      intent_ir: { ...config.intent_ir, features: config.intent_ir.features.filter((f) => f !== feature) }
    });
  };

  const addPage = () => {
    const pageName = newPage.trim().toLowerCase().replace(/\s+/g, "_");
    if (!pageName || !config) return;
    const exists = config.ui_schema.pages.some((p) => p.name === pageName);
    if (exists) return;
    const page = { name: pageName, components: ["table"], fields: ["id", "name"] };
    setEditableConfig({
      ...config,
      ui_schema: { ...config.ui_schema, pages: [...config.ui_schema.pages, page] }
    });
    setNewPage("");
  };

  const updateRolePermissions = (role, value) => {
    if (!config) return;
    const perms = value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    setEditableConfig({
      ...config,
      auth_rules: {
        ...config.auth_rules,
        roles: { ...config.auth_rules.roles, [role]: perms }
      }
    });
  };

  return (
    <div className="studio-shell">
      <aside className="builder-panel">
        <div className="builder-header">
          <div className="brand">
            <span className="brand-mark">C</span>
            <span className="brand-text">CRM Studio</span>
          </div>
          <span className={`status ${loading ? "pulse" : ""}`}>{status}</span>
        </div>
        {!authToken && (
          <div className="auth-card">
            <h3>Sign in (demo)</h3>
            <label className="label">Role</label>
            <select className="select" value={roleChoice} onChange={(e) => setRoleChoice(e.target.value)}>
              {roleOptions.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <label className="label">Plan</label>
            <select className="select" value={planChoice} onChange={(e) => setPlanChoice(e.target.value)}>
              <option value="free">free</option>
              <option value="premium">premium</option>
            </select>
            <button className="primary-btn" onClick={loginDemo} disabled={loading}>
              Login demo
            </button>
          </div>
        )}
        {authToken && authUser && (
          <div className="auth-bar">
            <div className="auth-pill">Role: {authUser.role}</div>
            <div className="auth-pill">Plan: {authUser.plan}</div>
            <button className="ghost-btn" onClick={logout}>
              Logout
            </button>
          </div>
        )}

        <h2>Requirements Chat</h2>
        <div className="chat-thread">
          {chatMessages.map((m, idx) => (
            <div key={`${m.role}-${idx}`} className={m.role === "user" ? "chat-bubble user" : "chat-bubble assistant"}>
              {m.text}
            </div>
          ))}
        </div>
        <div className="preset-row">
          {promptPresets.map((preset, idx) => (
            <button key={idx} className="chip" onClick={() => setPrompt(preset)}>
              Prompt {idx + 1}
            </button>
          ))}
        </div>
        <div className="chat-compose">
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Type your prompt..."
            rows={4}
            className="prompt-area"
          />
        </div>
        <label className="toggle">
          <input type="checkbox" checked={allowAssumptions} onChange={(e) => setAllowAssumptions(e.target.checked)} />
          <span>Auto-assume when requirements are ambiguous</span>
        </label>
        <label className="toggle">
          <input type="checkbox" checked={planMode} onChange={(e) => setPlanMode(e.target.checked)} />
          <span>Enable planning before generation</span>
        </label>
        <button className="primary-btn" onClick={onGenerate} disabled={!prompt.trim() || loading}>
          {loading ? "Generating Build..." : "Generate Build"}
        </button>

        <div className="flow-block">
          <h3>Generation Timeline</h3>
          <div className="timeline">
            {timeline.length === 0 && <p className="muted">No build activity yet.</p>}
            {timeline.map((t, idx) => (
              <div key={`${t.step}-${idx}`} className={`timeline-item ${t.state}`}>
                <span className="dot" />
                <span>{t.step}</span>
              </div>
            ))}
          </div>
        </div>

        {buildPlan.length > 0 && (
          <div className="flow-block">
            <h3>Implementation Plan</h3>
            <ol className="plan-list">
              {buildPlan.map((item, idx) => (
                <li key={`${item}-${idx}`}>{item}</li>
              ))}
            </ol>
          </div>
        )}

        <div className="flow-block">
          <h3>Refinement Prompt</h3>
          <div className="editor-row">
            <input
              className="editor-input"
              value={refineInput}
              onChange={(e) => setRefineInput(e.target.value)}
              placeholder="Add requirement (e.g., add invoice page)"
            />
            <button className="ghost-btn" onClick={applyRefinement}>Attach</button>
          </div>
        </div>
      </aside>

      <main className="preview-panel">
        <section className="center-preview">
          <div className="preview-topbar">
            <strong>Live CRM Preview</strong>
            <span className="muted">Current page: {currentPageLabel}</span>
          </div>
          <div className="output-panel dark-preview">
            {config ? (
              <div className="crm-demo">
                <aside className="crm-sidebar dark">
                  <h4>App Navigation</h4>
                  <div className="crm-nav">
                    {config.ui_schema.pages.map((p) => (
                      <button
                        key={p.name}
                        className={
                          selectedDemoPage?.name === p.name ? "crm-nav-item active" : "crm-nav-item"
                        }
                        disabled={!!authToken && !canReadPage(p.name)}
                        onClick={() => setDemoPage(p.name)}
                      >
                        {displayPageLabel(p.name)}
                        {!!authToken && !canReadPage(p.name) ? " (locked)" : ""}
                      </button>
                    ))}
                  </div>
                </aside>
                <section className="crm-main dark">
                  <div className="crm-topbar">
                    <strong>{currentPageLabel}</strong>
                    <span>
                      {authUser ? `${authUser.role} • ${authUser.plan}` : "Sign in to run"}
                    </span>
                  </div>

                  {!runtimeId || !authToken ? (
                    <p className="muted">Sign in and generate to run the website preview.</p>
                  ) : pageLoading && !runtimePage ? (
                    <p className="muted">Loading realtime data...</p>
                  ) : (
                    <>
                      {selectedDemoPage?.name === "dashboard_home" ? (
                        <>
                          <div className="crm-kpis">
                            {(runtimePage?.kpis ?? []).slice(0, 3).map((k, idx) => (
                              <div key={`${k.label}-${idx}`} className="kpi">
                                <span>{k.label}</span>
                                <strong>{k.value}</strong>
                              </div>
                            ))}
                            {(!runtimePage?.kpis || runtimePage.kpis.length === 0) && (
                              <div className="kpi" style={{ gridColumn: "span 3" }}>
                                <span>Dashboard access</span>
                                <strong>Locked</strong>
                              </div>
                            )}
                          </div>

                          <div className="crm-grid">
                            <article className={`crm-widget dark ${runtimePage?.locked ? "locked" : ""}`}>
                              <h5>Analytics Widget</h5>
                              {runtimePage?.locked ? (
                                <div className="lock-banner">
                                  <strong>Premium / permission required</strong>
                                  <div className="muted">Switch role/plan from the left to unlock.</div>
                                </div>
                              ) : (
                                renderMiniLineChart(runtimePage?.chart)
                              )}
                            </article>
                            <article className="crm-widget dark">
                              <h5>Quick Actions</h5>
                              <div className="pill-row">
                                <span className="pill soft">Auto refresh: {autoRefresh ? "On" : "Off"}</span>
                                <span className="pill soft">Last update: {runtimePage?.last_refreshed_at ?? "—"}</span>
                              </div>
                              <div style={{ marginTop: 10 }}>
                                <button className="ghost-btn" onClick={() => setAutoRefresh((v) => !v)}>
                                  {autoRefresh ? "Turn off" : "Turn on"} auto refresh
                                </button>
                              </div>
                              <div style={{ marginTop: 10 }}>
                                <button
                                  className="ghost-btn"
                                  onClick={() => fetchRuntimePage(selectedDemoPage?.name)}
                                >
                                  Refresh now
                                </button>
                              </div>
                            </article>
                          </div>
                        </>
                      ) : (
                        <>
                          <div className="crm-grid">
                            <article className={`crm-widget dark ${runtimePage?.locked ? "locked" : ""}`}>
                              <h5>Record Grid</h5>
                              {runtimePage?.locked ? (
                                <div className="lock-banner">
                                  <strong>Access denied</strong>
                                  <div className="muted">Your role cannot read this page/entity.</div>
                                </div>
                              ) : (
                                <>
                                  <div className="table-scroller">
                                    <table className="data-table">
                                      <thead>
                                        <tr>
                                          {(listFields ?? []).map((f) => (
                                            <th key={f}>{f}</th>
                                          ))}
                                        </tr>
                                      </thead>
                                      <tbody>
                                        {(runtimePage?.rows ?? []).slice(0, 6).map((row, i) => (
                                          <tr key={i}>
                                            {(listFields ?? []).map((f) => (
                                              <td key={`${i}-${f}`}>{String(row?.[f] ?? "")}</td>
                                            ))}
                                          </tr>
                                        ))}
                                      </tbody>
                                    </table>
                                  </div>
                                  {(runtimePage?.rows ?? []).length === 0 && <p className="muted">No rows.</p>}
                                </>
                              )}
                            </article>
                            <article className="crm-widget dark">
                              <h5>Form Preview</h5>
                              <div className="form-preview">
                                {(selectedDemoPage?.fields ?? []).slice(0, 4).map((f) => (
                                  <label key={f}>
                                    {f}
                                    <input disabled placeholder={`Enter ${f}`} />
                                  </label>
                                ))}
                              </div>
                            </article>
                          </div>
                        </>
                      )}
                    </>
                  )}
                </section>
              </div>
            ) : (
              <p className="muted">Generate config to see preview.</p>
            )}
          </div>
        </section>

        <aside className="right-inspector">
          <div className="preview-topbar">
            <div className="tabs">
              <button className={activeTab === "overview" ? "tab active" : "tab"} onClick={() => setActiveTab("overview")}>
                System Summary
              </button>
              <button className={activeTab === "editor" ? "tab active" : "tab"} onClick={() => setActiveTab("editor")}>
                Config Editor
              </button>
              <button className={activeTab === "json" ? "tab active" : "tab"} onClick={() => setActiveTab("json")}>
                Raw Config
              </button>
              <button className={activeTab === "errors" ? "tab active" : "tab"} onClick={() => setActiveTab("errors")}>
                Validation Logs
              </button>
            </div>
            <div className="actions">
              <button className="ghost-btn" onClick={copyJson} disabled={!result}>Copy Config</button>
              <button className="ghost-btn" onClick={downloadJson} disabled={!result}>Export Config</button>
            </div>
          </div>

          {metrics && (
            <div className="metrics">
              <div className="metric"><strong>{metrics.entities}</strong><span>Tables</span></div>
              <div className="metric"><strong>{metrics.endpoints}</strong><span>API Routes</span></div>
              <div className="metric"><strong>{metrics.pages}</strong><span>UI Pages</span></div>
              <div className="metric"><strong>{metrics.roles}</strong><span>User Roles</span></div>
            </div>
          )}

          <div className="output-panel">
            {activeTab === "overview" && renderOverview()}
            {activeTab === "json" && currentOutput && <pre>{JSON.stringify(currentOutput, null, 2)}</pre>}
            {activeTab === "errors" && error && <pre>{error}</pre>}
            {activeTab === "errors" && !error && <p className="muted">No errors captured.</p>}
            {activeTab === "editor" && config && (
            <div className="editor-grid">
              <section className="editor-section">
                <h3>Feature Toggles</h3>
                <div className="editor-row">
                  <input
                    className="editor-input"
                    value={newFeature}
                    onChange={(e) => setNewFeature(e.target.value)}
                    placeholder="add feature"
                  />
                  <button className="ghost-btn" onClick={addFeature}>Add</button>
                </div>
                <div className="pill-row">
                  {config.intent_ir.features.map((f) => (
                    <button key={f} className="pill removable" onClick={() => removeFeature(f)}>
                      {f} x
                    </button>
                  ))}
                </div>
              </section>

              <section className="editor-section">
                <h3>Page Registry</h3>
                <div className="editor-row">
                  <input
                    className="editor-input"
                    value={newPage}
                    onChange={(e) => setNewPage(e.target.value)}
                    placeholder="add page name"
                  />
                  <button className="ghost-btn" onClick={addPage}>Add</button>
                </div>
                <div className="pill-row">
                  {config.ui_schema.pages.map((p) => (
                    <span key={p.name} className="pill soft">{p.name}</span>
                  ))}
                </div>
              </section>

              <section className="editor-section">
                <h3>Access Control Matrix</h3>
                {Object.entries(config.auth_rules.roles).map(([role, perms]) => (
                  <div key={role} className="editor-role-row">
                    <label>{role}</label>
                    <input
                      className="editor-input"
                      value={Array.isArray(perms) ? perms.join(", ") : ""}
                      onChange={(e) => updateRolePermissions(role, e.target.value)}
                    />
                  </div>
                ))}
              </section>
            </div>
            )}
          </div>
        </aside>
      </main>
    </div>
  );
}
