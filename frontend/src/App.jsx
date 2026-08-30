import { useEffect, useMemo, useState } from "react";
import "./App.css";

/* ============================================================
   API CONFIG
============================================================ */

const API_BASE = (
  import.meta.env.VITE_API_BASE ||
  "https://bhc-tandp.onrender.com"
).replace(/\/$/, "");


/* ============================================================
   MAIN APP
============================================================ */

function App() {
  const [user, setUser] = useState(null);
  const [page, setPage] = useState("dashboard");
  const [mobileMenu, setMobileMenu] = useState(false);

  // ============================================================
  // LOGIN / PASSWORD
  // ============================================================

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");
  const [loginMessage, setLoginMessage] = useState("");

  // ============================================================
  // REPORTS
  // ============================================================

  const [reports, setReports] = useState([]);
  const [loadingReports, setLoadingReports] = useState(false);

  const [reportName, setReportName] = useState("");
  const [reportingPeriod, setReportingPeriod] = useState("");
  const [department, setDepartment] = useState("");
  const [file, setFile] = useState(null);

  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploadSuccess, setUploadSuccess] = useState(false);

  // ============================================================
  // RESTORE LOGIN SESSION
  // ============================================================

  useEffect(() => {
    restoreSession();
  }, []);

  async function restoreSession() {
    try {
      const response = await fetch(`${API_BASE}/api/me`, {
        method: "GET",
        credentials: "include",
      });

      if (!response.ok) {
        return;
      }

      const data = await response.json();

      if (data.success && data.user) {
        setUser(data.user);

        sessionStorage.setItem(
          "bhc_dtp_user",
          JSON.stringify(data.user)
        );
      }
    } catch {
      // Flask may not be running yet.
      // User can still reach the login screen.
    }
  }

  // ============================================================
  // LOAD REPORTS
  // ============================================================

  useEffect(() => {
    if (user) {
      if (page === "reports" || page === "dashboard") {
        loadReports();
      }
    }
  }, [user, page]);

  // ============================================================
  // ROLE
  // ============================================================

  const isSuperAdmin = user?.role === "superadmin";
  const isAdmin = user?.role === "admin";
  const isStaff = user?.role === "staff";

  const roleLabel = useMemo(() => {
    if (isSuperAdmin) return "SUPER ADMIN";
    if (isAdmin) return "ADMIN";
    return "STAFF";
  }, [isSuperAdmin, isAdmin]);

  // ============================================================
  // PASSWORD LOGIN
  // ============================================================

  async function login(event) {
    event.preventDefault();

    setLoginError("");
    setLoginMessage("");

    const identifier = username.trim();

    if (!identifier) {
      setLoginError(
        "Please enter your email, username, or staff ID."
      );
      return;
    }

    if (!password) {
      setLoginError("Please enter your password.");
      return;
    }

    setLoginLoading(true);

    try {
      const response = await fetch(`${API_BASE}/api/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        credentials: "include",
        body: JSON.stringify({
          username: identifier,
          password,
        }),
      });

      const data = await response.json();

      if (!response.ok || !data.success) {
        throw new Error(
          data.message ||
            data.error ||
            "Login failed."
        );
      }

      if (!data.user) {
        throw new Error(
          "Login succeeded but no user information was returned."
        );
      }

      sessionStorage.setItem(
        "bhc_dtp_user",
        JSON.stringify(data.user)
      );

      setUser(data.user);
      setPassword("");
      setLoginError("");
      setLoginMessage("");
      setPage("dashboard");
    } catch (error) {
      if (error.message === "Failed to fetch") {
        setLoginError(
          "Unable to connect to the BHC DTP server. Please make sure Flask is running."
        );
      } else {
        setLoginError(error.message);
      }
    } finally {
      setLoginLoading(false);
    }
  }

  // ============================================================
  // LOGOUT
  // ============================================================

  async function logout() {
    try {
      await fetch(`${API_BASE}/api/logout`, {
        method: "POST",
        credentials: "include",
      });
    } catch {
      // Clear local session even if backend is unavailable.
    }

    sessionStorage.removeItem("bhc_dtp_user");

    setUser(null);
    setUsername("");
    setPassword("");
    setPage("dashboard");
    setMobileMenu(false);
    setReports([]);
  }

  // ============================================================
  // LOAD REPORTS
  // ============================================================

  async function loadReports() {
    if (!user) return;

    setLoadingReports(true);

    try {
      let endpoint = `${API_BASE}/api/reports/my`;

      if (
        user.role === "superadmin" ||
        user.role === "admin"
      ) {
        endpoint = `${API_BASE}/api/admin/reports`;
      }

      const response = await fetch(endpoint, {
        method: "GET",
        credentials: "include",
      });

      if (!response.ok) {
        throw new Error("Reports endpoint unavailable.");
      }

      const data = await response.json();

      if (
        data.success &&
        Array.isArray(data.reports)
      ) {
        setReports(data.reports);
      } else {
        setReports([]);
      }
    } catch {
      setReports([]);
    } finally {
      setLoadingReports(false);
    }
  }

  // ============================================================
  // UPLOAD REPORT
  // ============================================================

  async function handleUpload(event) {
    event.preventDefault();

    if (!file) {
      setUploadSuccess(false);
      setUploadMessage("Please select a report file.");
      return;
    }

    setUploading(true);
    setUploadMessage("");

    const formData = new FormData();

    formData.append("file", file);
    formData.append("report_name", reportName);
    formData.append("reporting_period", reportingPeriod);
    formData.append("department", department);
    formData.append("notes", "");

    try {
      const response = await fetch(
        `${API_BASE}/api/reports`,
        {
          method: "POST",
          credentials: "include",
          body: formData,
        }
      );

      const data = await response.json();

      if (!response.ok || !data.success) {
        throw new Error(
          data.message ||
            data.error ||
            "Report upload failed."
        );
      }

      setUploadSuccess(true);

      setUploadMessage(
        "Report submitted successfully."
      );

      setReportName("");
      setReportingPeriod("");
      setDepartment("");
      setFile(null);

      const fileInput =
        document.getElementById("report-file");

      if (fileInput) {
        fileInput.value = "";
      }

      await loadReports();

      setTimeout(() => {
        setPage("reports");
      }, 900);
    } catch (error) {
      setUploadSuccess(false);

      setUploadMessage(
        error.message === "Failed to fetch"
          ? "Unable to connect to the BHC DTP server. Please make sure Flask is running."
          : error.message
      );
    } finally {
      setUploading(false);
    }
  }

  // ============================================================
  // LOGIN SCREEN
  // ============================================================

  if (!user) {
    return (
      <LoginScreen
        username={username}
        password={password}
        setUsername={setUsername}
        setPassword={setPassword}
        loading={loginLoading}
        error={loginError}
        message={loginMessage}
        onLogin={login}
      />
    );
  }

  // ============================================================
  // PORTAL
  // ============================================================

  return (
    <div className="portal">

      <div
        className={`mobile-overlay ${
          mobileMenu ? "show" : ""
        }`}
        onClick={() => setMobileMenu(false)}
      />

      <Sidebar
        page={page}
        setPage={(value) => {
          setPage(value);
          setMobileMenu(false);
        }}
        user={user}
        isSuperAdmin={isSuperAdmin}
        mobileMenu={mobileMenu}
      />

      <div className="main-area">

        <Topbar
          user={user}
          roleLabel={roleLabel}
          onMenu={() => setMobileMenu(true)}
          onLogout={logout}
        />

        <main className="content">

          {page === "dashboard" && (
            <Dashboard
              user={user}
              reports={reports}
              setPage={setPage}
            />
          )}

          {page === "reports" && (
            <Reports
              reports={reports}
              loading={loadingReports}
              setPage={setPage}
              canManage={
                isSuperAdmin ||
                isAdmin
              }
            />
          )}

          {page === "submit" && (
            <SubmitReport
              reportName={reportName}
              reportingPeriod={reportingPeriod}
              department={department}
              file={file}
              setReportName={setReportName}
              setReportingPeriod={setReportingPeriod}
              setDepartment={setDepartment}
              setFile={setFile}
              uploading={uploading}
              message={uploadMessage}
              success={uploadSuccess}
              onSubmit={handleUpload}
            />
          )}

          {page === "staff" &&
            isSuperAdmin && (
              <StaffManagement />
            )}

          {page === "students" && (
            <ComingSoon
              title="Students"
              description="Student records and placement supervision management."
              icon="🎓"
            />
          )}

          {page === "companies" && (
            <ComingSoon
              title="Companies"
              description="Manage placement and internship company information."
              icon="🏢"
            />
          )}

          {page === "followups" && (
            <ComingSoon
              title="Follow-ups"
              description="Track company contacts, HR follow-ups and placement activities."
              icon="📅"
            />
          )}

          {page === "analytics" && (
            <ComingSoon
              title="Reports & Analytics"
              description="Placement, training and report submission analytics."
              icon="📊"
            />
          )}

          {page === "audit" &&
            isSuperAdmin && (
              <ComingSoon
                title="Audit Log"
                description="Monitor important changes and administrative activity."
                icon="📝"
              />
            )}

          {page === "settings" && (
            <ComingSoon
              title="Settings"
              description="Portal configuration and account preferences."
              icon="⚙️"
            />
          )}

        </main>
      </div>
    </div>
  );
}


/* ============================================================
   LOGIN SCREEN
============================================================ */

function LoginScreen({
  username,
  password,
  setUsername,
  setPassword,
  loading,
  error,
  message,
  onLogin,
}) {
  return (
    <div className="login-page">

      <div className="login-glow glow-one" />
      <div className="login-glow glow-two" />

      <div className="login-wrapper">

        <div className="login-brand">

          <div className="college-mark">
            BHC
          </div>

          <div>

            <div className="brand-small">
              BISHOP HEBER COLLEGE
            </div>

            <h1>
              Deanery of Training
              <br />
              & Placements
            </h1>

            <p>
              BHC DTP Reporting Portal
            </p>

          </div>

        </div>

        <div className="login-card">

          <div className="login-card-heading">

            <span className="secure-badge">
              🔐 Secure Staff Access
            </span>

            <h2>
              Welcome back
            </h2>

            <p>
              Sign in to access the BHC DTP Portal.
            </p>

          </div>

          <form onSubmit={onLogin}>

            <div className="input-group">

              <label htmlFor="username">
                Staff Email / Username
              </label>

              <div className="input-wrapper">

                <span className="input-icon">
                  ✉
                </span>

                <input
                  id="username"
                  type="text"
                  value={username}
                  onChange={(e) =>
                    setUsername(e.target.value)
                  }
                  placeholder="Enter your email, username or staff ID"
                  autoComplete="username"
                  required
                />

              </div>

            </div>

            <div className="input-group">

              <label htmlFor="password">
                Password
              </label>

              <div className="input-wrapper">

                <span className="input-icon">
                  🔒
                </span>

                <input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(e) =>
                    setPassword(e.target.value)
                  }
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  required
                />

              </div>

            </div>

            {error && (
              <div className="login-error">
                <span>!</span>
                <div>{error}</div>
              </div>
            )}

            {message && (
              <div className="login-success-message">
                <span>✓</span>
                <div>{message}</div>
              </div>
            )}

            <button
              className="login-button"
              type="submit"
              disabled={loading}
            >

              {loading ? (
                <>
                  <span className="spinner" />
                  Signing in...
                </>
              ) : (
                <>
                  Sign In
                  <span>→</span>
                </>
              )}

            </button>

          </form>

          <div className="login-footer">

            <span>
              © {new Date().getFullYear()} Bishop Heber College
            </span>

            <span>•</span>

            <span>
              BHC DTP
            </span>

          </div>

        </div>

      </div>

    </div>
  );
}


/* ============================================================
   SIDEBAR
============================================================ */

function Sidebar({
  page,
  setPage,
  user,
  isSuperAdmin,
  mobileMenu,
}) {
  const mainItems = [
    {
      id: "dashboard",
      label: "Dashboard",
      icon: "⌂",
    },
    {
      id: "reports",
      label: "Reports",
      icon: "▤",
    },
    {
      id: "submit",
      label: "Submit Report",
      icon: "＋",
    },
  ];

  const managementItems = [
    {
      id: "students",
      label: "Students",
      icon: "♙",
    },
    {
      id: "companies",
      label: "Companies",
      icon: "▦",
    },
    {
      id: "followups",
      label: "Follow-ups",
      icon: "◷",
    },
    {
      id: "analytics",
      label: "Reports & Analytics",
      icon: "◒",
    },
  ];

  return (
    <aside
      className={`sidebar ${
        mobileMenu ? "mobile-open" : ""
      }`}
    >

      <div className="sidebar-brand">

        <div className="sidebar-logo">
          BHC
        </div>

        <div>
          <strong>
            BHC DTP
          </strong>

          <span>
            Reporting Portal
          </span>
        </div>

      </div>

      <div className="sidebar-user">

        <div className="avatar">
          {getInitials(user.name)}
        </div>

        <div className="sidebar-user-info">

          <strong>
            {user.name}
          </strong>

          <span>
            {formatRole(user.role)}
          </span>

        </div>

      </div>

      <nav>

        <div className="nav-title">
          MAIN
        </div>

        {mainItems.map((item) => (
          <NavItem
            key={item.id}
            item={item}
            active={page === item.id}
            onClick={() => setPage(item.id)}
          />
        ))}

        <div className="nav-title management-title">
          MANAGEMENT
        </div>

        {managementItems.map((item) => (
          <NavItem
            key={item.id}
            item={item}
            active={page === item.id}
            onClick={() => setPage(item.id)}
          />
        ))}

        {isSuperAdmin && (
          <>
            <div className="nav-title management-title">
              ADMINISTRATION
            </div>

            <NavItem
              item={{
                id: "staff",
                label: "Staff & Users",
                icon: "♙",
              }}
              active={page === "staff"}
              onClick={() => setPage("staff")}
            />

            <NavItem
              item={{
                id: "audit",
                label: "Audit Log",
                icon: "◉",
              }}
              active={page === "audit"}
              onClick={() => setPage("audit")}
            />
          </>
        )}

        <div className="nav-title management-title">
          SYSTEM
        </div>

        <NavItem
          item={{
            id: "settings",
            label: "Settings",
            icon: "⚙",
          }}
          active={page === "settings"}
          onClick={() => setPage("settings")}
        />

      </nav>

      <div className="sidebar-bottom">

        <div className="system-status">

          <span className="online-dot" />

          <div>
            <strong>
              Portal Online
            </strong>

            <small>
              System operational
            </small>
          </div>

        </div>

      </div>

    </aside>
  );
}


/* ============================================================
   NAV ITEM
============================================================ */

function NavItem({
  item,
  active,
  onClick,
}) {
  return (
    <button
      className={`nav-item ${
        active ? "active" : ""
      }`}
      onClick={onClick}
    >

      <span className="nav-icon">
        {item.icon}
      </span>

      <span>
        {item.label}
      </span>

      {active && (
        <span className="active-line" />
      )}

    </button>
  );
}


/* ============================================================
   TOPBAR
============================================================ */

function Topbar({
  user,
  roleLabel,
  onMenu,
  onLogout,
}) {
  return (
    <header className="topbar">

      <button
        className="mobile-menu-button"
        onClick={onMenu}
        aria-label="Open menu"
      >
        ☰
      </button>

      <div className="topbar-title">

        <span className="topbar-college">
          BISHOP HEBER COLLEGE
        </span>

        <strong>
          Deanery of Training & Placements
        </strong>

      </div>

      <div className="topbar-actions">

        <div className="topbar-role">

          <span className="online-dot" />

          {roleLabel}

        </div>

        <div className="topbar-user">

          <div className="avatar small">
            {getInitials(user.name)}
          </div>

          <div className="topbar-user-info">

            <strong>
              {user.name}
            </strong>

            <span>
              {user.username}
            </span>

          </div>

        </div>

        <button
          className="logout-button"
          onClick={onLogout}
          title="Sign out"
        >
          ↪
        </button>

      </div>
    </header>
  );
}


/* ============================================================
   DASHBOARD
============================================================ */

function Dashboard({
  user,
  reports,
  setPage,
}) {
  const reportCount = reports.length;

  const pendingCount = reports.filter(
    (report) =>
      [
        "Pending",
        "Submitted",
        "Under Review",
      ].includes(report.status)
  ).length;

  const approvedCount = reports.filter(
    (report) =>
      report.status === "Approved"
  ).length;

  return (
    <>
      <section className="welcome-section">

        <div>

          <span className="section-eyebrow">
            BHC DTP PORTAL
          </span>

          <h1>
            Good day,{" "}
            {getFirstName(user.name)}.
          </h1>

          <p>
            Manage training, placement activities
            and departmental reports from one place.
          </p>

        </div>

        <button
          className="primary-button"
          onClick={() => setPage("submit")}
        >
          <span>＋</span>
          Submit New Report
        </button>

      </section>

      <section className="stat-grid">

        <StatCard
          icon="▤"
          label="Total Reports"
          value={reportCount}
          detail="Submitted reports"
          type="blue"
        />

        <StatCard
          icon="◷"
          label="Pending Review"
          value={pendingCount}
          detail="Awaiting review"
          type="amber"
        />

        <StatCard
          icon="✓"
          label="Approved"
          value={approvedCount}
          detail="Approved reports"
          type="green"
        />

        <StatCard
          icon="↗"
          label="This Month"
          value="—"
          detail="Current reporting period"
          type="purple"
        />

      </section>

      <section className="dashboard-grid">

        <div className="panel">

          <div className="panel-header">

            <div>

              <span className="section-eyebrow">
                QUICK ACCESS
              </span>

              <h2>
                Frequently used
              </h2>

            </div>

          </div>

          <div className="quick-actions">

            <QuickAction
              icon="📄"
              title="Submit a Report"
              description="Upload a departmental report"
              onClick={() => setPage("submit")}
            />

            <QuickAction
              icon="▤"
              title="View Reports"
              description="Browse submitted reports"
              onClick={() => setPage("reports")}
            />

            <QuickAction
              icon="🏢"
              title="Companies"
              description="Placement & internship partners"
              onClick={() => setPage("companies")}
            />

            <QuickAction
              icon="📊"
              title="Analytics"
              description="View portal statistics"
              onClick={() => setPage("analytics")}
            />

          </div>

        </div>

        <div className="panel">

          <div className="panel-header">

            <div>

              <span className="section-eyebrow">
                SYSTEM
              </span>

              <h2>
                Portal status
              </h2>

            </div>

            <span className="status-badge success">
              Operational
            </span>

          </div>

          <div className="status-list">

            <StatusRow
              label="Portal"
              value="Online"
              ok
            />

            <StatusRow
              label="Google Drive"
              value="Connected"
              ok
            />

            <StatusRow
              label="Database"
              value="Connected"
              ok
            />

            <StatusRow
              label="Your access"
              value={formatRole(user.role)}
              ok
            />

          </div>

        </div>

      </section>

      <section className="panel recent-panel">

        <div className="panel-header">

          <div>

            <span className="section-eyebrow">
              ACTIVITY
            </span>

            <h2>
              Recent reports
            </h2>

          </div>

          <button
            className="text-button"
            onClick={() => setPage("reports")}
          >
            View all →
          </button>

        </div>

        {reports.length === 0 ? (
          <EmptyState
            icon="▤"
            title="No reports yet"
            description="Submitted reports will appear here."
            action="Submit your first report"
            onClick={() => setPage("submit")}
          />
        ) : (
          <ReportList
            reports={reports.slice(0, 5)}
          />
        )}

      </section>
    </>
  );
}


/* ============================================================
   STAT CARD
============================================================ */

function StatCard({
  icon,
  label,
  value,
  detail,
  type,
}) {
  return (
    <div className={`stat-card ${type}`}>

      <div className="stat-top">

        <div className="stat-icon">
          {icon}
        </div>

        <span className="stat-shine" />

      </div>

      <div className="stat-value">
        {value}
      </div>

      <div className="stat-label">
        {label}
      </div>

      <div className="stat-detail">
        {detail}
      </div>

    </div>
  );
}


/* ============================================================
   QUICK ACTION
============================================================ */

function QuickAction({
  icon,
  title,
  description,
  onClick,
}) {
  return (
    <button
      className="quick-action"
      onClick={onClick}
    >

      <div className="quick-icon">
        {icon}
      </div>

      <div>

        <strong>
          {title}
        </strong>

        <span>
          {description}
        </span>

      </div>

      <span className="quick-arrow">
        →
      </span>

    </button>
  );
}


/* ============================================================
   STATUS ROW
============================================================ */

function StatusRow({
  label,
  value,
  ok,
}) {
  return (
    <div className="status-row">

      <span>
        {label}
      </span>

      <strong>

        <i
          className={
            ok
              ? "ok-dot"
              : "warning-dot"
          }
        />

        {value}

      </strong>

    </div>
  );
}


/* ============================================================
   REPORTS
============================================================ */

function Reports({
  reports,
  loading,
  setPage,
  canManage,
}) {
  return (
    <>
      <PageHeading
        eyebrow="DOCUMENT MANAGEMENT"
        title="Reports"
        description="View and manage reports submitted to the BHC DTP Portal."
        action={
          <button
            className="primary-button"
            onClick={() => setPage("submit")}
          >
            ＋ Submit Report
          </button>
        }
      />

      <div className="filter-bar">

        <div className="search-box">
          <span>⌕</span>

          <input
            placeholder="Search reports..."
          />
        </div>

        <select>
          <option>
            All Departments
          </option>

          <option>
            DTP
          </option>

          <option>
            BHC
          </option>
        </select>

        <select>
          <option>
            All Periods
          </option>

          <option>
            August 2026
          </option>

          <option>
            July 2026
          </option>
        </select>

      </div>

      <div className="panel report-panel">

        {loading ? (
          <LoadingState />
        ) : reports.length === 0 ? (

          <EmptyState
            icon="▤"
            title="No reports found"
            description="There are currently no reports available."
            action="Submit a report"
            onClick={() => setPage("submit")}
          />

        ) : (

          <>

            <div className="desktop-report-table">

              <table>

                <thead>

                  <tr>

                    <th>
                      REPORT
                    </th>

                    <th>
                      PERIOD
                    </th>

                    <th>
                      DEPARTMENT
                    </th>

                    <th>
                      SUBMITTED BY
                    </th>

                    <th>
                      STATUS
                    </th>

                    {canManage && (
                      <th>
                        ACTION
                      </th>
                    )}

                  </tr>

                </thead>

                <tbody>

                  {reports.map(
                    (report, index) => (

                      <tr
                        key={
                          report.id ||
                          index
                        }
                      >

                        <td>

                          <div className="report-name">

                            <div className="file-icon">
                              📄
                            </div>

                            <strong>
                              {report.report_name ||
                                report.fileName ||
                                report.name ||
                                "Report"}
                            </strong>

                          </div>

                        </td>

                        <td>
                          {report.reporting_period ||
                            "—"}
                        </td>

                        <td>
                          {report.department ||
                            "—"}
                        </td>

                        <td>
                          {report.submitted_by ||
                            report.submittedByName ||
                            "—"}
                        </td>

                        <td>

                          <span className="status-badge success">
                            {report.status ||
                              "Submitted"}
                          </span>

                        </td>

                        {canManage && (
                          <td>

                            <button className="icon-action">
                              ⋮
                            </button>

                          </td>
                        )}

                      </tr>

                    )
                  )}

                </tbody>

              </table>

            </div>

            <div className="mobile-report-list">

              <ReportList
                reports={reports}
              />

            </div>

          </>

        )}

      </div>
    </>
  );
}


/* ============================================================
   REPORT LIST
============================================================ */

function ReportList({
  reports,
}) {
  return (
    <div className="report-list">

      {reports.map(
        (report, index) => (

          <div
            className="report-list-item"
            key={
              report.id ||
              index
            }
          >

            <div className="file-icon">
              📄
            </div>

            <div className="report-list-info">

              <strong>
                {report.report_name ||
                  report.fileName ||
                  report.name ||
                  "Report"}
              </strong>

              <span>

                {report.department ||
                  "Department"}

                {" • "}

                {report.reporting_period ||
                  "Period"}

              </span>

            </div>

            <span className="status-badge success">
              {report.status ||
                "Submitted"}
            </span>

          </div>

        )
      )}

    </div>
  );
}


/* ============================================================
   SUBMIT REPORT
============================================================ */

function SubmitReport({
  reportName,
  reportingPeriod,
  department,
  file,
  setReportName,
  setReportingPeriod,
  setDepartment,
  setFile,
  uploading,
  message,
  success,
  onSubmit,
}) {
  return (
    <>
      <PageHeading
        eyebrow="DOCUMENT SUBMISSION"
        title="Submit Report"
        description="Complete the details below and upload the required departmental report."
      />

      <div className="form-layout">

        <div className="panel form-panel">

          <form onSubmit={onSubmit}>

            <div className="form-section-title">
              <span>01</span>
              Report Information
            </div>

            <div className="form-grid">

              <div className="form-field full">

                <label htmlFor="report-name">
                  Report Name
                  <Required />
                </label>

                <input
                  id="report-name"
                  type="text"
                  value={reportName}
                  onChange={(e) =>
                    setReportName(e.target.value)
                  }
                  placeholder="e.g. Monthly Placement Activity Report"
                  required
                />

              </div>

              <div className="form-field">

                <label htmlFor="reporting-period">
                  Reporting Period
                  <Required />
                </label>

                <input
                  id="reporting-period"
                  type="text"
                  value={reportingPeriod}
                  onChange={(e) =>
                    setReportingPeriod(
                      e.target.value
                    )
                  }
                  placeholder="e.g. August 2026"
                  required
                />

              </div>

              <div className="form-field">

                <label htmlFor="department">
                  Department
                  <Required />
                </label>

                <select
                  id="department"
                  value={department}
                  onChange={(e) =>
                    setDepartment(e.target.value)
                  }
                  required
                >

                  <option value="">
                    Select department
                  </option>

                  <option value="DTP">
                    Deanery of Training & Placements
                  </option>

                  <option value="BHC">
                    Bishop Heber College
                  </option>

                </select>

              </div>

            </div>

            <div className="form-section-title file-section-title">
              <span>02</span>
              Report File
            </div>

            <label
              htmlFor="report-file"
              className={`drop-zone ${
                file ? "has-file" : ""
              }`}
            >

              <input
                id="report-file"
                type="file"
                accept=".pdf,.doc,.docx,.xls,.xlsx"
                onChange={(e) =>
                  setFile(
                    e.target.files?.[0] ||
                      null
                  )
                }
                required
              />

              <div className="upload-icon">
                {file ? "✓" : "↑"}
              </div>

              {file ? (
                <>
                  <strong>
                    {file.name}
                  </strong>

                  <span>
                    File selected successfully
                  </span>
                </>
              ) : (
                <>
                  <strong>
                    Click to select your report
                  </strong>

                  <span>
                    Upload PDF, DOC, DOCX, XLS or XLSX
                  </span>
                </>
              )}

            </label>

            {message && (
              <div
                className={`form-message ${
                  success
                    ? "success"
                    : "error"
                }`}
              >

                <span>
                  {success ? "✓" : "!"}
                </span>

                <strong>
                  {message}
                </strong>

              </div>
            )}

            <button
              className="submit-button"
              type="submit"
              disabled={uploading}
            >

              {uploading ? (
                <>
                  <span className="spinner" />
                  Uploading to Google Drive...
                </>
              ) : (
                <>
                  Submit Report
                  <span>→</span>
                </>
              )}

            </button>

          </form>

        </div>

        <div className="submission-info">

          <div className="info-card">

            <div className="info-card-icon">
              🔐
            </div>

            <h3>
              Secure Submission
            </h3>

            <p>
              Your report is securely processed and
              stored in the BHC DTP Google Drive.
            </p>

          </div>

          <div className="info-card">

            <div className="info-card-icon">
              ✓
            </div>

            <h3>
              Before submitting
            </h3>

            <ul>

              <li>
                Check the reporting period.
              </li>

              <li>
                Select the correct department.
              </li>

              <li>
                Make sure the file is final.
              </li>

              <li>
                Use a clear report filename.
              </li>

            </ul>

          </div>

        </div>

      </div>
    </>
  );
}


/* ============================================================
   STAFF MANAGEMENT
============================================================ */

function StaffManagement() {
  const staff = [
    {
      name: "Mr. Joel John N.",
      role: "Super Admin",
      email: "ijacksparrowoffcial@gmail.com",
      status: "Active",
    },
    {
      name: "Mr. M. Rayan Weeber",
      role: "Admin",
      email: "Not configured",
      status: "Active",
    },
    {
      name: "Ms. Nancy Lidiya",
      role: "Staff",
      email: "Not configured",
      status: "Active",
    },
    {
      name: "Mr. Chinnadurai",
      role: "Staff",
      email: "Not configured",
      status: "Active",
    },
    {
      name: "Mr. Solomon",
      role: "Staff",
      email: "Not configured",
      status: "Active",
    },
    {
      name: "Mr. Samuel",
      role: "Staff",
      email: "Not configured",
      status: "Active",
    },
    {
      name: "Ms. Gokila",
      role: "Staff",
      email: "Not configured",
      status: "Active",
    },
    {
      name: "Mr. Daniel",
      role: "Staff",
      email: "Not configured",
      status: "Active",
    },
  ];

  return (
    <>
      <PageHeading
        eyebrow="ADMINISTRATION"
        title="Staff & Users"
        description="Manage BHC DTP staff accounts, access and registered email addresses."
      />

      <div className="admin-notice">

        <span>🛡</span>

        <div>

          <strong>
            Super Admin control
          </strong>

          <p>
            You can manage staff access, email addresses
            and account status from this section.
          </p>

        </div>

      </div>

      <div className="panel staff-panel">

        <div className="staff-mobile-list">

          {staff.map(
            (member) => (

              <div
                className="staff-card"
                key={member.name}
              >

                <div className="staff-avatar">
                  {getInitials(member.name)}
                </div>

                <div className="staff-details">

                  <strong>
                    {member.name}
                  </strong>

                  <span>
                    {member.role}
                  </span>

                  <small>
                    {member.email}
                  </small>

                </div>

                <button className="manage-button">
                  Manage
                </button>

              </div>

            )
          )}

        </div>

        <div className="desktop-report-table staff-table">

          <table>

            <thead>

              <tr>

                <th>
                  STAFF MEMBER
                </th>

                <th>
                  ROLE
                </th>

                <th>
                  EMAIL
                </th>

                <th>
                  STATUS
                </th>

                <th>
                  ACTION
                </th>

              </tr>

            </thead>

            <tbody>

              {staff.map(
                (member) => (

                  <tr
                    key={member.name}
                  >

                    <td>

                      <div className="staff-table-name">

                        <div className="staff-avatar">
                          {getInitials(
                            member.name
                          )}
                        </div>

                        <strong>
                          {member.name}
                        </strong>

                      </div>

                    </td>

                    <td>
                      {member.role}
                    </td>

                    <td>
                      {member.email}
                    </td>

                    <td>

                      <span className="status-badge success">
                        {member.status}
                      </span>

                    </td>

                    <td>

                      <button className="manage-button">
                        Manage
                      </button>

                    </td>

                  </tr>

                )
              )}

            </tbody>

          </table>

        </div>

      </div>
    </>
  );
}


/* ============================================================
   COMMON
============================================================ */

function PageHeading({
  eyebrow,
  title,
  description,
  action,
}) {
  return (
    <section className="page-heading">

      <div>

        <span className="section-eyebrow">
          {eyebrow}
        </span>

        <h1>
          {title}
        </h1>

        <p>
          {description}
        </p>

      </div>

      {action && (
        <div>
          {action}
        </div>
      )}

    </section>
  );
}


/* ============================================================
   EMPTY STATE
============================================================ */

function EmptyState({
  icon,
  title,
  description,
  action,
  onClick,
}) {
  return (
    <div className="empty-state">

      <div className="empty-icon">
        {icon}
      </div>

      <h3>
        {title}
      </h3>

      <p>
        {description}
      </p>

      {action && (
        <button
          className="text-button"
          onClick={onClick}
        >
          {action} →
        </button>
      )}

    </div>
  );
}


/* ============================================================
   LOADING STATE
============================================================ */

function LoadingState() {
  return (
    <div className="loading-state">

      <span className="large-spinner" />

      <strong>
        Loading reports...
      </strong>

    </div>
  );
}


/* ============================================================
   COMING SOON
============================================================ */

function ComingSoon({
  title,
  description,
  icon,
}) {
  return (
    <>
      <PageHeading
        eyebrow="BHC DTP MANAGEMENT"
        title={title}
        description={description}
      />

      <div className="panel coming-soon">

        <div className="coming-icon">
          {icon}
        </div>

        <h2>
          {title} Management
        </h2>

        <p>
          This module is ready for integration with
          the BHC DTP database.
        </p>

        <span className="coming-badge">
          MODULE IN DEVELOPMENT
        </span>

      </div>
    </>
  );
}


/* ============================================================
   REQUIRED
============================================================ */

function Required() {
  return (
    <span className="required">
      *
    </span>
  );
}


/* ============================================================
   HELPERS
============================================================ */

function getInitials(name = "") {
  return name
    .replace(
      /^(Mr\.|Ms\.|Mrs\.)\s*/i,
      ""
    )
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(
      (part) => part[0]
    )
    .join("")
    .toUpperCase();
}


function getFirstName(name = "") {
  const clean = name.replace(
    /^(Mr\.|Ms\.|Mrs\.)\s*/i,
    ""
  );

  return (
    clean.split(" ")[0] ||
    "Staff"
  );
}


function formatRole(role) {
  if (role === "superadmin") {
    return "Super Admin";
  }

  if (role === "admin") {
    return "Administrator";
  }

  return "Staff Member";
}


export default App;