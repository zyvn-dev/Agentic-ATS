const API = '/api/v1';
let token = localStorage.getItem('ats_token');
let currentUser = null;

async function api(path, opts = {}) {
    const headers = { ...opts.headers };
    if (token) headers['Authorization'] = `Bearer ${token}`;
    if (opts.body && !(opts.body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(opts.body);
    }
    const res = await fetch(`${API}${path}`, { ...opts, headers });
    if (res.status === 401) { logout(); throw new Error('Unauthorized'); }
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || 'Request failed');
    }
    if (res.status === 204) return null;
    return res.json();
}

function toast(msg, type = 'info') {
    const el = document.getElementById('toast');
    el.textContent = msg;
    el.className = 'toast show';
    if (type === 'error') el.style.background = '#dc2626';
    else if (type === 'success') el.style.background = '#16a34a';
    else el.style.background = '#1e293b';
    setTimeout(() => el.className = 'toast', 3000);
}

function show(id) {
    document.querySelectorAll('.page').forEach(p => p.classList.add('hidden'));
    const page = document.getElementById(id);
    if (page) page.classList.remove('hidden');
    document.querySelectorAll('.nav-links a').forEach(a => {
        a.classList.toggle('active', a.dataset.page === id);
    });
}

// Auth
async function login(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    try {
        const data = await api('/auth/login', {
            method: 'POST',
            body: form,
        });
        token = data.access_token;
        localStorage.setItem('ats_token', token);
        await loadUser();
        show('dashboard');
        loadDashboard();
    } catch (err) { toast(err.message, 'error'); }
}

async function register(e) {
    e.preventDefault();
    const form = e.target;
    try {
        await api('/auth/register', {
            method: 'POST',
            body: {
                email: form.email.value,
                password: form.password.value,
                full_name: form.full_name.value,
                role: form.role.value,
            },
        });
        toast('Registered! Please login.', 'success');
        show('login-page');
    } catch (err) { toast(err.message, 'error'); }
}

async function loadUser() {
    try {
        currentUser = await api('/auth/me');
        document.getElementById('user-name').textContent = currentUser.full_name;
        document.getElementById('app-nav').classList.remove('hidden');
        document.getElementById('auth-section').classList.add('hidden');
    } catch { logout(); }
}

function logout() {
    token = null;
    currentUser = null;
    localStorage.removeItem('ats_token');
    document.getElementById('app-nav').classList.add('hidden');
    document.getElementById('auth-section').classList.remove('hidden');
    show('login-page');
}

// Dashboard
async function loadDashboard() {
    try {
        const [jobs, resumes] = await Promise.all([
            api('/jobs/'),
            api('/resumes/'),
        ]);
        document.getElementById('stat-jobs').textContent = jobs.length;
        document.getElementById('stat-resumes').textContent = resumes.length;

        let totalCandidates = 0;
        let pending = 0;
        for (const job of jobs) {
            try {
                const candidates = await api(`/ranking/candidates/${job.id}`);
                totalCandidates += candidates.length;
                pending += candidates.filter(c => c.status === 'new' || c.status === 'shortlisted').length;
            } catch {}
        }
        document.getElementById('stat-candidates').textContent = totalCandidates;
        document.getElementById('stat-pending').textContent = pending;
    } catch (err) { toast(err.message, 'error'); }
}

// Jobs
async function loadJobs() {
    try {
        const jobs = await api('/jobs/');
        const tbody = document.getElementById('jobs-table');
        if (!jobs.length) {
            tbody.innerHTML = '<tr><td colspan="5" class="empty-state">No jobs yet. Create one to get started.</td></tr>';
            return;
        }
        tbody.innerHTML = jobs.map(j => `
            <tr>
                <td><a href="#" onclick="viewJob('${j.id}')" class="font-semibold">${esc(j.title)}</a></td>
                <td>${esc(j.department || '-')}</td>
                <td><span class="badge ${j.status === 'open' ? 'badge-green' : 'badge-gray'}">${j.status}</span></td>
                <td>${new Date(j.created_at).toLocaleDateString()}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="runRanking('${j.id}')">Rank</button>
                    <button class="btn btn-sm btn-outline" onclick="viewCandidates('${j.id}')">Candidates</button>
                </td>
            </tr>
        `).join('');
    } catch (err) { toast(err.message, 'error'); }
}

async function createJob(e) {
    e.preventDefault();
    const f = e.target;
    try {
        await api('/jobs/', {
            method: 'POST',
            body: {
                title: f.title.value,
                department: f.department.value,
                description: f.description.value,
                requirements: f.requirements.value.split('\n').filter(Boolean),
                must_haves: f.must_haves.value.split('\n').filter(Boolean),
                nice_to_haves: f.nice_to_haves.value.split('\n').filter(Boolean),
                location: f.location.value,
                salary_range: f.salary_range.value,
            },
        });
        toast('Job created!', 'success');
        f.reset();
        show('jobs-page');
        loadJobs();
    } catch (err) { toast(err.message, 'error'); }
}

async function viewJob(jobId) {
    try {
        const job = await api(`/jobs/${jobId}`);
        document.getElementById('job-detail-content').innerHTML = `
            <h3>${esc(job.title)}</h3>
            <p class="text-muted">${esc(job.department || '')} ${job.location ? '· ' + esc(job.location) : ''}</p>
            <div class="section">
                <h4>Description</h4>
                <p>${esc(job.description)}</p>
            </div>
            <div class="section">
                <h4>Requirements</h4>
                <ul>${(job.requirements || []).map(r => `<li>${esc(r)}</li>`).join('')}</ul>
            </div>
            <div class="section">
                <h4>Must-Haves</h4>
                <ul>${(job.must_haves || []).map(r => `<li>${esc(r)}</li>`).join('')}</ul>
            </div>
            <div style="margin-top:16px">
                <button class="btn btn-primary" onclick="runRanking('${job.id}')">Run Ranking</button>
                <button class="btn btn-outline" onclick="viewCandidates('${job.id}')">View Candidates</button>
            </div>
        `;
        show('job-detail-page');
    } catch (err) { toast(err.message, 'error'); }
}

// Resumes
async function uploadResume(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    try {
        const res = await api('/resumes/upload', { method: 'POST', body: form });
        toast(`Resume uploaded! Confidence: ${(res.parse_confidence * 100).toFixed(0)}%`, 'success');
        e.target.reset();
        loadResumes();
    } catch (err) { toast(err.message, 'error'); }
}

async function loadResumes() {
    try {
        const resumes = await api('/resumes/');
        const tbody = document.getElementById('resumes-table');
        if (!resumes.length) {
            tbody.innerHTML = '<tr><td colspan="5" class="empty-state">No resumes uploaded yet.</td></tr>';
            return;
        }
        tbody.innerHTML = resumes.map(r => `
            <tr>
                <td>${esc(r.filename)}</td>
                <td>${(r.skills || []).slice(0, 5).map(s => `<span class="badge badge-blue">${esc(s)}</span>`).join(' ')}</td>
                <td>${r.experience_years ? r.experience_years + ' yrs' : '-'}</td>
                <td>${r.parse_confidence ? (r.parse_confidence * 100).toFixed(0) + '%' : '-'}</td>
                <td><button class="btn btn-sm btn-danger" onclick="deleteResume('${r.id}')">Delete</button></td>
            </tr>
        `).join('');
    } catch (err) { toast(err.message, 'error'); }
}

async function deleteResume(id) {
    if (!confirm('Delete this resume? This will erase all PII and the file.')) return;
    try {
        await api(`/resumes/${id}`, { method: 'DELETE' });
        toast('Resume deleted and PII erased', 'success');
        loadResumes();
    } catch (err) { toast(err.message, 'error'); }
}

// Ranking
async function runRanking(jobId) {
    toast('Starting ranking pipeline...', 'info');
    try {
        const run = await api('/ranking/run', {
            method: 'POST',
            body: { job_id: jobId },
        });
        toast(`Ranking ${run.status}! ${run.reranked_count} candidates scored.`, 'success');
        viewCandidates(jobId);
    } catch (err) { toast(err.message, 'error'); }
}

async function viewCandidates(jobId) {
    try {
        const candidates = await api(`/ranking/candidates/${jobId}`);
        const container = document.getElementById('candidates-list');
        if (!candidates.length) {
            container.innerHTML = '<div class="empty-state"><h3>No candidates ranked yet</h3><p>Upload resumes and run ranking first.</p></div>';
            show('candidates-page');
            return;
        }
        container.innerHTML = `
            <table><thead><tr><th>Rank</th><th>Score</th><th>Status</th><th>Skills Match</th><th>Gaps</th><th>Actions</th></tr></thead>
            <tbody>${candidates.map(c => {
                const scoreClass = (c.overall_score || 0) >= 0.7 ? 'score-high' : (c.overall_score || 0) >= 0.4 ? 'score-mid' : 'score-low';
                return `<tr>
                    <td><strong>#${c.rank || '-'}</strong></td>
                    <td><span class="score ${scoreClass}">${((c.overall_score || 0) * 100).toFixed(0)}</span></td>
                    <td><span class="badge ${c.status === 'shortlisted' ? 'badge-green' : c.status === 'rejected' ? 'badge-red' : 'badge-gray'}">${c.status}</span></td>
                    <td>${(c.subscores || []).filter(s => s.criterion === 'skills_match').map(s => (s.score * 100).toFixed(0) + '%').join('') || '-'}</td>
                    <td>${(c.gaps || []).length} gaps</td>
                    <td>
                        <button class="btn btn-sm btn-outline" onclick="viewEvidence('${c.id}')">Evidence</button>
                        <button class="btn btn-sm btn-success" onclick="requestApproval('${c.id}', 'advance')">Advance</button>
                        <button class="btn btn-sm btn-danger" onclick="requestApproval('${c.id}', 'reject')">Reject</button>
                    </td>
                </tr>`;
            }).join('')}</tbody></table>
        `;
        show('candidates-page');
    } catch (err) { toast(err.message, 'error'); }
}

async function viewEvidence(candidateId) {
    try {
        const c = await api(`/ranking/candidate/${candidateId}`);
        const drawer = document.getElementById('evidence-drawer');
        const overlay = document.getElementById('drawer-overlay');

        let html = `<button class="drawer-close" onclick="closeDrawer()" aria-label="Close">&times;</button>`;
        html += `<h3>Candidate Evidence</h3>`;
        html += `<p class="score ${(c.overall_score || 0) >= 0.7 ? 'score-high' : 'score-mid'}">Score: ${((c.overall_score || 0) * 100).toFixed(0)}%</p>`;

        if (c.explanation) html += `<p style="margin:12px 0">${esc(c.explanation)}</p>`;

        html += `<h4 style="margin-top:20px">Subscores</h4>`;
        for (const sub of (c.subscores || [])) {
            const pct = (sub.score * 100).toFixed(0);
            const color = sub.score >= 0.7 ? '#16a34a' : sub.score >= 0.4 ? '#d97706' : '#dc2626';
            html += `<div class="subscore">
                <div class="subscore-header"><span>${esc(sub.criterion)}</span><span>${pct}% (w: ${sub.weight})</span></div>
                <div class="subscore-bar"><div class="subscore-fill" style="width:${pct}%;background:${color}"></div></div>
            </div>`;
            for (const ev of (sub.evidence || [])) {
                html += `<div class="evidence-item"><p>${esc(ev.text)}</p><div class="source">Section: ${esc(ev.section)} | Offset: ${ev.start_offset}-${ev.end_offset}${ev.page ? ' | Page: ' + ev.page : ''}</div></div>`;
            }
            for (const gap of (sub.gaps || [])) {
                html += `<div class="gap-item">${esc(gap)}</div>`;
            }
        }

        if (c.model_ids_used?.length) {
            html += `<h4 style="margin-top:20px">Models Used</h4>`;
            html += c.model_ids_used.map(m => `<span class="badge badge-blue">${esc(m)}</span>`).join(' ');
        }

        drawer.innerHTML = html;
        drawer.classList.add('open');
        overlay.classList.add('open');
    } catch (err) { toast(err.message, 'error'); }
}

function closeDrawer() {
    document.getElementById('evidence-drawer').classList.remove('open');
    document.getElementById('drawer-overlay').classList.remove('open');
}

async function requestApproval(candidateId, action) {
    const reason = prompt(`Reason for ${action}:`);
    if (reason === null) return;
    try {
        await api(`/approvals/${candidateId}`, {
            method: 'POST',
            body: { action, reason },
        });
        toast(`${action} approval requested`, 'success');
    } catch (err) { toast(err.message, 'error'); }
}

// Approvals
async function loadApprovals() {
    try {
        const approvals = await api('/approvals/pending');
        const container = document.getElementById('approvals-list');
        if (!approvals.length) {
            container.innerHTML = '<div class="empty-state"><h3>No pending approvals</h3></div>';
            return;
        }
        container.innerHTML = approvals.map(a => `
            <div class="card approval-card">
                <div class="card-header">
                    <span class="badge ${a.action === 'reject' ? 'badge-red' : a.action === 'offer' ? 'badge-green' : 'badge-yellow'}">${a.action.toUpperCase()}</span>
                    <span class="text-muted">${new Date(a.created_at).toLocaleString()}</span>
                </div>
                <p>${a.reason || 'No reason provided'}</p>
                <div style="margin-top:12px;display:flex;gap:8px">
                    <button class="btn btn-sm btn-success" onclick="approveAction('${a.id}')">Approve</button>
                    <button class="btn btn-sm btn-danger" onclick="denyAction('${a.id}')">Deny</button>
                </div>
            </div>
        `).join('');
    } catch (err) { toast(err.message, 'error'); }
}

async function approveAction(id) {
    try {
        await api(`/approvals/${id}/approve`, { method: 'POST' });
        toast('Approved!', 'success');
        loadApprovals();
    } catch (err) { toast(err.message, 'error'); }
}

async function denyAction(id) {
    try {
        await api(`/approvals/${id}/deny`, { method: 'POST' });
        toast('Denied', 'info');
        loadApprovals();
    } catch (err) { toast(err.message, 'error'); }
}

// Models
async function loadModels() {
    try {
        const data = await api('/models/');
        const container = document.getElementById('models-list');
        container.innerHTML = data.models.map(m => `
            <div class="card model-card">
                <div class="card-header">
                    <span class="card-title">${esc(m.id)}</span>
                    <span class="badge badge-blue">${esc(m.task)}</span>
                </div>
                <p>${esc(m.description || '')}</p>
                <div class="model-meta">
                    <span>v${esc(m.version)}</span>
                    ${m.p95_latency_ms ? `<span>p95: ${m.p95_latency_ms}ms</span>` : ''}
                    ${m.cost_per_1k_tokens ? `<span>$${m.cost_per_1k_tokens}/1k tokens</span>` : ''}
                    ${m.dimensions ? `<span>${m.dimensions}d</span>` : ''}
                    ${m.licence ? `<span>${esc(m.licence)}</span>` : ''}
                    ${m.owner ? `<span>Owner: ${esc(m.owner)}</span>` : ''}
                </div>
                ${m.known_limits ? `<div style="margin-top:8px"><strong>Limits:</strong> ${m.known_limits.map(l => esc(l)).join('; ')}</div>` : ''}
                ${m.fallback ? `<div style="margin-top:4px"><strong>Fallback:</strong> ${esc(m.fallback)}</div>` : ''}
            </div>
        `).join('');
    } catch (err) { toast(err.message, 'error'); }
}

function esc(s) { const d = document.createElement('div'); d.textContent = s || ''; return d.innerHTML; }

// Navigation
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.nav-links a').forEach(a => {
        a.addEventListener('click', e => {
            e.preventDefault();
            const page = a.dataset.page;
            show(page);
            if (page === 'dashboard') loadDashboard();
            if (page === 'jobs-page') loadJobs();
            if (page === 'resumes-page') loadResumes();
            if (page === 'approvals-page') loadApprovals();
            if (page === 'models-page') loadModels();
        });
    });

    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') closeDrawer();
    });

    if (token) {
        loadUser().then(() => { show('dashboard'); loadDashboard(); });
    } else {
        show('login-page');
    }
});
