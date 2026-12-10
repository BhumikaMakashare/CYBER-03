import { useState } from 'react'
import './App.css'

type PageName =
  | 'Overview'
  | 'Agents'
  | 'Authority'
  | 'Delegation'
  | 'Approvals'
  | 'Runtime Security'
  | 'Revocation'
  | 'Audit & Assurance'
  | 'Settings'

function App() {
  const [darkMode, setDarkMode] = useState(true)
  const [activePage, setActivePage] = useState<PageName>('Overview')
  const [approvalStatus, setApprovalStatus] = useState('Pending')

  const navigation: PageName[] = [
    'Overview',
    'Agents',
    'Authority',
    'Delegation',
    'Approvals',
    'Runtime Security',
    'Revocation',
    'Audit & Assurance',
    'Settings',
  ]

  const metrics = [
    { label: 'REGISTERED AGENTS', value: '12', change: '+2' },
    { label: 'ACTIVE DELEGATIONS', value: '8', change: '+3' },
    { label: 'AUTHORIZATION DECISIONS', value: '1,248', change: '+14%' },
    { label: 'PENDING APPROVALS', value: '3', change: '—' },
    { label: 'BLOCKED ACTIONS', value: '17', change: '-26%' },
  ]

  const activity = [
    { text: 'Refund Agent attempted a high-value refund', time: '2m ago', type: 'lime' },
    { text: 'Authorization denied (limit exceeded)', time: '2m ago', type: 'red' },
    { text: 'Approval requested from Human Authority', time: '3m ago', type: 'orange' },
    { text: 'Delegated authority evaluated (Support → Refund)', time: '5m ago', type: 'violet' },
    { text: 'Permission revoked for Payment Agent', time: '12m ago', type: 'orange' },
  ]

  const pageDetails: Record<Exclude<PageName, 'Overview'>, {
    eyebrow: string
    description: string
    cards: { title: string; value: string; detail: string }[]
    rows: { name: string; detail: string; status: string }[]
  }> = {
    Agents: {
      eyebrow: 'IDENTITY & INVENTORY / 02',
      description: 'REGISTER, IDENTIFY AND MONITOR AI AGENTS OPERATING WITHIN THE ORGANISATION.',
      cards: [
        { title: 'REGISTERED AGENTS', value: '12', detail: 'Known agent identities' },
        { title: 'ACTIVE AGENTS', value: '8', detail: 'Currently authorised' },
        { title: 'RESTRICTED', value: '2', detail: 'Limited permissions' },
      ],
      rows: [
        { name: 'Support Agent', detail: 'SUP-001 · Ticket access', status: 'ACTIVE' },
        { name: 'Refund Agent', detail: 'REF-008 · Refund processing', status: 'ACTIVE' },
        { name: 'Payment Agent', detail: 'PAY-004 · Payment execution', status: 'RESTRICTED' },
        { name: 'Escalation Agent', detail: 'ESC-002 · Approval routing', status: 'ACTIVE' },
      ],
    },
    Authority: {
      eyebrow: 'PERMISSION GOVERNANCE / 03',
      description: 'DEFINE WHAT EACH AI AGENT IS ALLOWED TO DO, AND UNDER WHICH CONDITIONS.',
      cards: [
        { title: 'AUTHORITY POLICIES', value: '24', detail: 'Configured permission rules' },
        { title: 'ALLOW RULES', value: '18', detail: 'Actions permitted by policy' },
        { title: 'RESTRICTED RULES', value: '6', detail: 'Limits and conditions' },
      ],
      rows: [
        { name: 'Read customer complaints', detail: 'Support Agent · Read-only access', status: 'ALLOWED' },
        { name: 'Create support tickets', detail: 'Support Agent · Ticket system', status: 'ALLOWED' },
        { name: 'Process refunds ≤ ₹50,000', detail: 'Refund Agent · Transaction limit', status: 'CONDITIONAL' },
        { name: 'Process refunds > ₹50,000', detail: 'Requires human approval', status: 'ESCALATION' },
      ],
    },
    Delegation: {
      eyebrow: 'AUTHORITY TRANSFER / 04',
      description: 'TRACK DELEGATED PERMISSIONS, THEIR SOURCE, SCOPE AND VALIDITY.',
      cards: [
        { title: 'ACTIVE DELEGATIONS', value: '8', detail: 'Currently valid grants' },
        { title: 'EXPIRED', value: '2', detail: 'No longer effective' },
        { title: 'PENDING REVIEW', value: '1', detail: 'Awaiting verification' },
      ],
      rows: [
        { name: 'Support → Refund Agent', detail: 'Customer case handling · Limited scope', status: 'ACTIVE' },
        { name: 'Manager → Refund Agent', detail: 'Refund authority · Up to ₹50,000', status: 'ACTIVE' },
        { name: 'Support → Payment Agent', detail: 'Payment handoff · Case-bound', status: 'ACTIVE' },
        { name: 'Admin → Escalation Agent', detail: 'Route sensitive actions for review', status: 'ACTIVE' },
      ],
    },
    Approvals: {
      eyebrow: 'HUMAN-IN-THE-LOOP / 05',
      description: 'REVIEW ACTIONS THAT EXCEED AN AGENT’S CURRENT AUTHORITY.',
      cards: [
        { title: 'PENDING REQUESTS', value: '3', detail: 'Require human decision' },
        { title: 'APPROVED TODAY', value: '7', detail: 'Reviewed and authorised' },
        { title: 'DENIED TODAY', value: '2', detail: 'Rejected by reviewer' },
      ],
      rows: [
        { name: 'Refund Agent · REF-008', detail: 'Process refund above ₹50,000', status: approvalStatus.toUpperCase() },
        { name: 'Payment Agent · PAY-004', detail: 'Execute payment outside normal limit', status: 'PENDING' },
        { name: 'Support Agent · SUP-001', detail: 'Access restricted customer record', status: 'PENDING' },
      ],
    },
    'Runtime Security': {
      eyebrow: 'LIVE AUTHORIZATION / 06',
      description: 'CHECK AGENT ACTIONS AT RUNTIME BEFORE THEY REACH PROTECTED SYSTEMS.',
      cards: [
        { title: 'DECISIONS TODAY', value: '1,248', detail: 'Authorization checks' },
        { title: 'ALLOWED', value: '82%', detail: 'Within granted authority' },
        { title: 'DENIED', value: '12%', detail: 'Blocked by policy' },
      ],
      rows: [
        { name: 'Refund Agent · Refund request', detail: 'Within transaction limit', status: 'ALLOW' },
        { name: 'Payment Agent · Payment execution', detail: 'Authority limit exceeded', status: 'DENY' },
        { name: 'Refund Agent · High-value refund', detail: 'Human approval required', status: 'NEEDS APPROVAL' },
        { name: 'Support Agent · Ticket creation', detail: 'Valid delegated permission', status: 'ALLOW' },
      ],
    },
    Revocation: {
      eyebrow: 'ACCESS LIFECYCLE / 07',
      description: 'WITHDRAW AGENT PERMISSIONS AND STOP FURTHER ACTIONS WHEN AUTHORITY CHANGES.',
      cards: [
        { title: 'ACTIVE PERMISSIONS', value: '31', detail: 'Current permission grants' },
        { title: 'REVOKED TODAY', value: '4', detail: 'Access withdrawn' },
        { title: 'AGENTS RESTRICTED', value: '2', detail: 'Under access review' },
      ],
      rows: [
        { name: 'Payment Agent · PAY-004', detail: 'Payment execution permission', status: 'REVOKED' },
        { name: 'Refund Agent · REF-008', detail: 'High-value refund permission', status: 'NOT GRANTED' },
        { name: 'Support Agent · SUP-001', detail: 'Ticket creation permission', status: 'ACTIVE' },
      ],
    },
    'Audit & Assurance': {
      eyebrow: 'TRACEABILITY & EVIDENCE / 08',
      description: 'REVIEW DECISIONS, POLICY CHECKS AND ENFORCEMENT EVENTS WITH AN AUDIT TRAIL.',
      cards: [
        { title: 'AUDIT EVENTS', value: '5,642', detail: 'Recorded system events' },
        { title: 'DECISIONS LOGGED', value: '1,248', detail: 'Authorization records' },
        { title: 'POLICY ALERTS', value: '6', detail: 'Events flagged for review' },
      ],
      rows: [
        { name: 'Authorization decision recorded', detail: 'Refund Agent · 2 minutes ago', status: 'LOGGED' },
        { name: 'Action denied by policy', detail: 'Payment Agent · 2 minutes ago', status: 'LOGGED' },
        { name: 'Approval request created', detail: 'Refund Agent · 3 minutes ago', status: 'LOGGED' },
        { name: 'Permission revoked', detail: 'Payment Agent · 12 minutes ago', status: 'LOGGED' },
      ],
    },
    Settings: {
      eyebrow: 'PLATFORM CONFIGURATION / 09',
      description: 'ORGANISATION PROFILE AND SECURITY PLATFORM CONFIGURATION.',
      cards: [
        { title: 'ORGANISATION', value: 'ACME', detail: 'Current workspace' },
        { title: 'POLICY MODE', value: 'STRICT', detail: 'Default deny unless authorised' },
        { title: 'AUDIT LOGGING', value: 'ACTIVE', detail: 'Decision trail enabled' },
      ],
      rows: [
        { name: 'Organisation name', detail: 'Acme Corporation', status: 'CONFIGURED' },
        { name: 'Authorization engine', detail: 'Policy-based runtime checks', status: 'ACTIVE' },
        { name: 'Enforcement gateway', detail: 'Protected action execution', status: 'ACTIVE' },
        { name: 'Audit logging', detail: 'Authorization and enforcement events', status: 'ACTIVE' },
      ],
    },
  }

  const renderSectionPage = (page: Exclude<PageName, 'Overview'>) => {
    const details = pageDetails[page]

    return (
      <section className="overview section-page">
        <div className="page-heading">
          <span className="eyebrow">CYBER-03 / {details.eyebrow}</span>
          <h1>{page.toUpperCase()} <span className="heading-arrow">↗</span></h1>
          <p>{details.description}</p>
        </div>

        <section className="metrics section-metrics">
          {details.cards.map((card, index) => (
            <article className={`metric ${index === 0 ? 'highlight' : ''}`} key={card.title}>
              <p>{card.title}</p>
              <h2>{card.value}</h2>
              <span>{card.detail}</span>
            </article>
          ))}
        </section>

        <section className="topology section-list">
          <div className="section-heading">
            <div>
              <h3>{page.toUpperCase()} DIRECTORY</h3>
              <p>DEMO DATA · ORGANISATION WORKSPACE</p>
            </div>
            <span className="live-label">● SYSTEM VIEW</span>
          </div>

          <div className="directory-list">
            {details.rows.map((row) => (
              <article className="directory-row" key={row.name}>
                <div>
                  <strong>{row.name}</strong>
                  <p>{row.detail}</p>
                </div>
                <span className="directory-status">{row.status}</span>
              </article>
            ))}
          </div>
        </section>

        {page === 'Approvals' && approvalStatus === 'Pending' && (
          <section className="approval section-approval">
            <div className="section-heading">
              <h3>REVIEW REF-008</h3>
              <span>HIGH VALUE</span>
            </div>
            <p className="review-copy">Refund Agent requests authority to process a refund above ₹50,000. This exceeds its inherited permission limit.</p>
            <div className="approval-actions">
              <button className="approve" onClick={() => setApprovalStatus('Approved')}>APPROVE ↗</button>
              <button className="deny" onClick={() => setApprovalStatus('Denied')}>DENY</button>
            </div>
          </section>
        )}
      </section>
    )
  }

  return (
    <main className={`dashboard ${darkMode ? 'dark' : 'light'}`}>
      <aside className="sidebar">
        <div className="brand">
          <h2>◩ CYBER-03</h2>
          <p>AI AGENT SECURITY &amp;<br />AUTHORIZATION PLATFORM</p>
        </div>

        <nav className="navigation">
          {navigation.map((item) => (
            <button
              key={item}
              className={`nav-item ${activePage === item ? 'active' : ''}`}
              onClick={() => setActivePage(item)}
            >
              <span>/ {item}</span>
              {item === 'Approvals' && <span className="badge">3</span>}
            </button>
          ))}
        </nav>

        <div className="organisation">
          <span>▦ Acme Corporation</span>
          <span>⌄</span>
        </div>
      </aside>

      <section className="main-content">
        <header className="topbar">
          <div className="org-label">
            <span>[ ORGANISATION ]</span>
            <strong>ACME CORPORATION ⌄</strong>
          </div>

          <div className="top-actions">
            <button
              className="theme-toggle"
              onClick={() => setDarkMode((previous) => !previous)}
            >
              {darkMode ? '☼ LIGHT' : '◐ DARK'}
            </button>
            <button className="icon-button" aria-label="Notifications">♧</button>
            <div className="avatar">AD</div>
          </div>
        </header>

        <div className="workspace">
          {activePage === 'Overview' ? (
            <>
              <section className="overview">
                <div className="page-heading">
                  <span className="eyebrow">SECURITY CONTROL CENTER / 01</span>
                  <h1>
                    AI AGENT<br />
                    SECURITY<br />
                    OVERVIEW <span className="heading-arrow">↗</span>
                  </h1>
                  <p>
                    MONITOR, GOVERN AND SECURE AUTONOMOUS AI ACTIVITY
                    ACROSS YOUR ORGANISATION.
                  </p>
                </div>

                <section className="metrics">
                  {metrics.map((metric, index) => (
                    <article
                      className={`metric ${index === 2 ? 'highlight' : ''}`}
                      key={metric.label}
                    >
                      <p>{metric.label}</p>
                      <h2>{metric.value}</h2>
                      <span>↗ {metric.change}</span>
                    </article>
                  ))}
                </section>

                <section className="topology">
                  <div className="section-heading">
                    <div>
                      <h3>AGENT TOPOLOGY</h3>
                      <p>DELEGATION &amp; AUTHORITY FLOW</p>
                    </div>
                    <span className="live-label">● LIVE</span>
                  </div>

                  <div className="agent-flow">
                    <div
                          className="flow-node support"
                          onMouseMove={(event) => {
                            const rect = event.currentTarget.getBoundingClientRect()
                            const x = (event.clientX - rect.left) / rect.width
                            const y = (event.clientY - rect.top) / rect.height
                            const tiltX = (0.5 - y) * 12
                            const tiltY = (x - 0.5) * 12
                            event.currentTarget.style.transform = `perspective(700px) rotateX(${tiltX}deg) rotateY(${tiltY}deg) translateY(-4px)`
                            event.currentTarget.style.setProperty('--pointer-x', `${x * 100}%`)
                            event.currentTarget.style.setProperty('--pointer-y', `${y * 100}%`)
                          }}
                          onMouseLeave={(event) => {
                            event.currentTarget.style.transform = ''
                            event.currentTarget.style.setProperty('--pointer-x', '50%')
                            event.currentTarget.style.setProperty('--pointer-y', '50%')
                          }}
                        >
                      <span className="node-symbol">✳</span>
                      <div>
                        <strong>Support Agent</strong>
                        <small>Ticket access</small>
                      </div>
                    </div>

                    <div className="flow-link" />

                    <div className="flow-middle">
                      <div
                          className="flow-node refund"
                          onMouseMove={(event) => {
                            const rect = event.currentTarget.getBoundingClientRect()
                            const x = (event.clientX - rect.left) / rect.width
                            const y = (event.clientY - rect.top) / rect.height
                            const tiltX = (0.5 - y) * 12
                            const tiltY = (x - 0.5) * 12
                            event.currentTarget.style.transform = `perspective(700px) rotateX(${tiltX}deg) rotateY(${tiltY}deg) translateY(-4px)`
                            event.currentTarget.style.setProperty('--pointer-x', `${x * 100}%`)
                            event.currentTarget.style.setProperty('--pointer-y', `${y * 100}%`)
                          }}
                          onMouseLeave={(event) => {
                            event.currentTarget.style.transform = ''
                            event.currentTarget.style.setProperty('--pointer-x', '50%')
                            event.currentTarget.style.setProperty('--pointer-y', '50%')
                          }}
                        >
                        <span className="node-symbol">✳</span>
                        <div>
                          <strong>Refund Agent</strong>
                          <small>Refunds ≤ ₹50,000</small>
                        </div>
                      </div>

                      <div className="flow-branches">
                        <div className="branch-line" />
                        <div
                          className="flow-node payment"
                          onMouseMove={(event) => {
                            const rect = event.currentTarget.getBoundingClientRect()
                            const x = (event.clientX - rect.left) / rect.width
                            const y = (event.clientY - rect.top) / rect.height
                            const tiltX = (0.5 - y) * 12
                            const tiltY = (x - 0.5) * 12
                            event.currentTarget.style.transform = `perspective(700px) rotateX(${tiltX}deg) rotateY(${tiltY}deg) translateY(-4px)`
                            event.currentTarget.style.setProperty('--pointer-x', `${x * 100}%`)
                            event.currentTarget.style.setProperty('--pointer-y', `${y * 100}%`)
                          }}
                          onMouseLeave={(event) => {
                            event.currentTarget.style.transform = ''
                            event.currentTarget.style.setProperty('--pointer-x', '50%')
                            event.currentTarget.style.setProperty('--pointer-y', '50%')
                          }}
                        >
                          <span className="node-symbol">✳</span>
                          <div>
                            <strong>Payment Agent</strong>
                            <small>Payment execution</small>
                          </div>
                        </div>
                        <div
                          className="flow-node escalation"
                          onMouseMove={(event) => {
                            const rect = event.currentTarget.getBoundingClientRect()
                            const x = (event.clientX - rect.left) / rect.width
                            const y = (event.clientY - rect.top) / rect.height
                            const tiltX = (0.5 - y) * 12
                            const tiltY = (x - 0.5) * 12
                            event.currentTarget.style.transform = `perspective(700px) rotateX(${tiltX}deg) rotateY(${tiltY}deg) translateY(-4px)`
                            event.currentTarget.style.setProperty('--pointer-x', `${x * 100}%`)
                            event.currentTarget.style.setProperty('--pointer-y', `${y * 100}%`)
                          }}
                          onMouseLeave={(event) => {
                            event.currentTarget.style.transform = ''
                            event.currentTarget.style.setProperty('--pointer-x', '50%')
                            event.currentTarget.style.setProperty('--pointer-y', '50%')
                          }}
                        >
                          <span className="node-symbol">✳</span>
                          <div>
                            <strong>Escalation Agent</strong>
                            <small>Human approval</small>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="topology-footer">
                    <span>4 AGENTS</span>
                    <span>3 AUTHORITY LINKS</span>
                    <span>1 APPROVAL PATH</span>
                  </div>
                </section>

                <section className="lower-section">
                  <div className="section-heading">
                    <div>
                      <h3>AUTHORIZATION OVERVIEW</h3>
                      <p>RUNTIME DECISION DISTRIBUTION</p>
                    </div>
                  </div>

                  <div className="decision-bars">
                    <div className="decision-row">
                      <span>Allowed</span>
                      <div className="bar-track"><div className="bar allow" /></div>
                      <strong>82%</strong>
                    </div>
                    <div className="decision-row">
                      <span>Denied</span>
                      <div className="bar-track"><div className="bar denied" /></div>
                      <strong>12%</strong>
                    </div>
                    <div className="decision-row">
                      <span>Approval required</span>
                      <div className="bar-track"><div className="bar approval-bar" /></div>
                      <strong>6%</strong>
                    </div>
                  </div>
                </section>
              </section>

              <aside className="activity-panel">
                <section className="approval">
                  <div className="section-heading">
                    <h3>APPROVAL REQUEST</h3>
                    <span>03</span>
                  </div>

                  <div className="request-title">
                    <span className="request-icon">↗</span>
                    <div>
                      <h3>Refund Agent requests additional authority.</h3>
                      <p>AGENT ID: REF-008 / HIGH VALUE REFUND</p>
                    </div>
                  </div>

                  <div className="permission-row">
                    <span>REQUESTED PERMISSION</span>
                    <strong>Process refund &gt; ₹50,000</strong>
                  </div>

                  <div className="permission-row">
                    <span>INHERITED AUTHORITY</span>
                    <strong>Refunds ≤ ₹50,000</strong>
                  </div>

                  <div className="approval-actions">
                    <button
                      className="approve"
                      disabled={approvalStatus !== 'Pending'}
                      onClick={() => setApprovalStatus('Approved')}
                    >
                      {approvalStatus === 'Approved' ? 'APPROVED ✓' : 'APPROVE ↗'}
                    </button>
                    <button
                      className="deny"
                      disabled={approvalStatus !== 'Pending'}
                      onClick={() => setApprovalStatus('Denied')}
                    >
                      {approvalStatus === 'Denied' ? 'DENIED' : 'DENY'}
                    </button>
                  </div>

                  {approvalStatus !== 'Pending' && (
                    <p className="approval-feedback">
                      Request status: {approvalStatus}
                    </p>
                  )}
                </section>

                <section className="security-activity">
                  <div className="section-heading">
                    <h3>RECENT SECURITY ACTIVITY</h3>
                    <span className="live-label">● LIVE</span>
                  </div>

                  {activity.map((event) => (
                    <div className="event" key={event.text}>
                      <span className={`event-dot ${event.type}`} />
                      <p>{event.text}</p>
                      <time>{event.time}</time>
                    </div>
                  ))}
                </section>

                <section className="system-status">
                  <div className="section-heading">
                    <h3>SYSTEM STATUS</h3>
                    <span className="live-label">● SECURE</span>
                  </div>
                  <div className="status-item">
                    <span>Authorization engine</span>
                    <strong>Operational</strong>
                  </div>
                  <div className="status-item">
                    <span>Enforcement gateway</span>
                    <strong>Operational</strong>
                  </div>
                  <div className="status-item">
                    <span>Audit logging</span>
                    <strong>Active</strong>
                  </div>
                </section>
              </aside>
            </>
          ) : (
            renderSectionPage(activePage)
          )}
        </div>
      </section>
    </main>
  )
}

export default App
