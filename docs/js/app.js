const state = { data: null, activeGameType: null, charts: {} };
const COLORS = { green: '#367b5e', dark: '#245d49', orange: '#d56e3d', pale: '#bdd7c5', red: '#cc7358', grid: '#e8ece8' };

async function loadDashboard() {
    const status = document.getElementById('source-status');
    const button = document.getElementById('refresh-button');
    status.textContent = 'Loading data…';
    button.disabled = true;
    try {
        const response = await fetch(`data/dashboard.json?refresh=${Date.now()}`, { cache: 'no-store' });
        if (!response.ok) throw new Error(`Data request failed (${response.status})`);
        const result = await response.json();
        if (result.error) throw new Error(result.error);
        state.data = result;
        initializeFilters();
        renderAll();
        const warningRows = result.warnings?.length || 0;
        const loaded = result.metadata.generated_at ? new Date(result.metadata.generated_at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : '';
        status.textContent = `${result.summary.days} field days · updated ${loaded}`;
        document.getElementById('footer-source').textContent = `Source: ${result.metadata.source} · ${result.metadata.source_sheet} worksheet`;
        renderWarnings();
        if (warningRows) status.title = `${warningRows} record(s) need review`;
    } catch (error) {
        status.textContent = 'Could not load the data';
        const banner = document.getElementById('quality-banner');
        banner.hidden = false;
        banner.textContent = error.message;
    } finally {
        button.disabled = false;
    }
}

function initializeFilters() {
    const years = state.data.metadata.years || [];
    for (const select of document.querySelectorAll('.season-select')) {
        select.replaceChildren(new Option('All time', 'all'));
        years.forEach(year => select.add(new Option(String(year), String(year))));
    }
    const overview = document.getElementById('overview-season');
    overview.replaceChildren(new Option('All time', 'all'));
    years.forEach(year => overview.add(new Option(String(year), String(year))));
    const player = document.getElementById('history-player');
    player.replaceChildren(new Option('All players', ''));
    state.data.metadata.players.forEach(name => player.add(new Option(name, name)));

    const gameWrap = document.getElementById('game-type-buttons');
    gameWrap.replaceChildren();
    const types = state.data.metadata.game_types || [];
    state.activeGameType = types[0] || null;
    types.forEach((type, index) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = `choice-btn${index === 0 ? ' active' : ''}`;
        button.textContent = type;
        button.addEventListener('click', () => {
            state.activeGameType = type;
            gameWrap.querySelectorAll('button').forEach(item => item.classList.toggle('active', item === button));
            renderGameType();
        });
        gameWrap.append(button);
    });
}

function scopeFor(id) { return document.getElementById(id)?.value || 'all'; }
function scoped(key, selectorId) { return state.data[key]?.[scopeFor(selectorId)] || []; }
function statPct(wins, losses, ties = 0) {
    const total = wins + losses + ties;
    return total ? `${((wins + ties / 2) / total * 100).toFixed(1)}%` : '—';
}
function pct(value) { return value === null || value === undefined ? '—' : `${(value * 100).toFixed(1)}%`; }
function asCell(text, className = '') { return { text: text === null || text === undefined ? '—' : String(text), className }; }

function renderTable(tableId, headers, rows, emptyText = 'No records for this selection.') {
    const table = document.getElementById(tableId);
    table.replaceChildren();
    const thead = document.createElement('thead');
    const headRow = document.createElement('tr');
    headers.forEach(label => { const th = document.createElement('th'); th.textContent = label; headRow.append(th); });
    thead.append(headRow);
    table.append(thead);
    const tbody = document.createElement('tbody');
    if (!rows.length) {
        const tr = document.createElement('tr'); const td = document.createElement('td');
        td.colSpan = headers.length; td.textContent = emptyText; td.className = 'muted'; tr.append(td); tbody.append(tr);
    } else {
        rows.forEach(row => {
            const tr = document.createElement('tr');
            row.forEach(value => {
                const td = document.createElement('td');
                const cell = value && typeof value === 'object' && 'text' in value ? value : asCell(value);
                td.textContent = cell.text;
                if (cell.className) td.className = cell.className;
                tr.append(td);
            });
            tbody.append(tr);
        });
    }
    table.append(tbody);
}

function metricCard(label, value, meta) {
    const card = document.createElement('article'); card.className = 'metric-card';
    const name = document.createElement('div'); name.className = 'metric-label'; name.textContent = label;
    const number = document.createElement('div'); number.className = 'metric-value'; number.textContent = value;
    const note = document.createElement('div'); note.className = 'metric-meta'; note.textContent = meta;
    card.append(name, number, note); return card;
}

function renderOverview() {
    const season = scopeFor('overview-season');
    const days = season === 'all' ? state.data.days : state.data.days.filter(day => String(day.year) === season);
    const playerCount = new Set(days.flatMap(day => [...day.teams.team1, ...day.teams.team2])).size;
    const team1Wins = days.filter(day => day.score.team1 > day.score.team2).length;
    const team2Wins = days.length - team1Wins - days.filter(day => day.score.team1 === day.score.team2).length;
    const scopedAwards = state.data.awards[season] || state.data.awards.all;
    const mvpCount = (scopedAwards.mvp || []).reduce((sum, row) => sum + row.awards, 0);
    const metrics = document.getElementById('overview-metrics'); metrics.replaceChildren(
        metricCard('Field days', days.length, season === 'all' ? 'All recorded seasons' : `${season} season`),
        metricCard('Players', playerCount, 'Unique players in this period'),
        metricCard('Team 1 wins', team1Wins, `${team2Wins} Team 2 wins`),
        metricCard('MVP awards', mvpCount, 'Awards recorded for this period'),
    );
    const years = state.data.metadata.years;
    const yearlyWins = years.map(year => {
        const subset = state.data.days.filter(day => day.year === year);
        return { year, wins: subset.filter(day => day.score.team1 > day.score.team2).length, losses: subset.filter(day => day.score.team1 < day.score.team2).length };
    });
    drawChart('season-chart', 'bar', {
        labels: yearlyWins.map(row => String(row.year)),
        datasets: [
            { label: 'Team 1 wins', data: yearlyWins.map(row => row.wins), backgroundColor: COLORS.green, borderRadius: 5 },
            { label: 'Team 2 wins', data: yearlyWins.map(row => row.losses), backgroundColor: COLORS.pale, borderRadius: 5 },
        ],
    }, { responsive: true, maintainAspectRatio: false, scales: { x: { grid: { display: false } }, y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: COLORS.grid } } } });
    const rankings = (state.data.rankings[season] || []).slice(0, 8).reverse();
    drawChart('overview-elo-chart', 'bar', { labels: rankings.map(row => row.name), datasets: [{ label: 'Elo', data: rankings.map(row => row.rating), backgroundColor: COLORS.dark, borderRadius: 5 }] }, horizontalOptions());
    renderHistoryTable('recent-table', days.slice().sort((a, b) => b.date.localeCompare(a.date) || b.excel_row - a.excel_row).slice(0, 5));
}

function renderPlayerStats() {
    const rows = scoped('stats', 'players-season');
    const types = state.data.metadata.game_types;
    const headers = ['Player', 'Days record', 'Days %', 'Games record', 'Games %', ...types.flatMap(type => [`${type} sets`, `${type} %`]), 'MVP', 'Clown'];
    const values = rows.map(row => [
        row.name,
        row.days_record,
        pct(row.days_pct),
        row.games_record,
        pct(row.games_pct),
        ...types.flatMap(type => { const key = typeKey(type); return [row[`${key}_record`], pct(row[`${key}_pct`])]; }),
        row.mvp,
        row.clown,
    ]);
    renderTable('player-stats-table', headers, values);
}

function renderRankings() {
    const rows = scoped('rankings', 'rankings-season');
    renderTable('rankings-table', ['Rank', 'Player', 'Elo', 'Field days'], rows.map(row => [row.rank, row.name, row.rating.toFixed(1), row.days_played]));
    const chartRows = rows.slice(0, 15).reverse();
    drawChart('elo-chart', 'bar', { labels: chartRows.map(row => row.name), datasets: [{ label: 'Elo rating', data: chartRows.map(row => row.rating), backgroundColor: COLORS.green, borderRadius: 5 }] }, horizontalOptions());
}

function typeKey(type) { return type.toLowerCase().replace(/[^a-z0-9]/g, ''); }
function renderGameType() {
    const type = state.activeGameType;
    const series = (scoped('game_types', 'game-season').find(item => item.type === type)?.players) || [];
    renderTable('game-table', ['Player', 'Series', 'Series record', 'Series %', 'Set record', 'Set %'], series.map(row => [row.name, row.series_played, row.series_record, pct(row.series_pct), row.sets_record, pct(row.sets_pct)]));
    const top = series.slice(0, 12).reverse();
    drawChart('game-chart', 'bar', { labels: top.map(row => row.name), datasets: [{ label: `${type || 'Game'} series win %`, data: top.map(row => row.series_pct === null ? 0 : row.series_pct * 100), backgroundColor: COLORS.orange, borderRadius: 5 }] }, { ...horizontalOptions(), scales: { ...horizontalOptions().scales, x: { ...horizontalOptions().scales.x, max: 100, ticks: { callback: value => `${value}%` } } } });
}

function renderChemistry() {
    const min = Number(document.getElementById('chemistry-min').value || 1);
    const query = document.getElementById('chemistry-search').value.trim().toLowerCase();
    const rows = scoped('chemistry', 'chemistry-season').filter(row => row.days_together >= min && (!query || row.player1.toLowerCase().includes(query) || row.player2.toLowerCase().includes(query)));
    renderTable('chemistry-table', ['Player 1', 'Player 2', 'Days together', 'Pair record', 'Pair win %', 'Share of P1 days', 'Share of P2 days'], rows.map(row => [row.player1, row.player2, row.days_together, row.record, pct(row.win_pct), pct(row.share_player1_days), pct(row.share_player2_days)]));
}

function renderHistoryTable(tableId = 'history-table', days = null) {
    if (!days) {
        const season = scopeFor('history-season');
        const player = document.getElementById('history-player').value;
        const query = document.getElementById('history-search').value.trim().toLowerCase();
        days = state.data.days.filter(day => {
            if (season !== 'all' && String(day.year) !== season) return false;
            if (player && !day.teams.team1.includes(player) && !day.teams.team2.includes(player)) return false;
            const text = [day.display_date, ...day.teams.team1, ...day.teams.team2, ...day.games.map(game => game.raw), day.awards.mvp, day.awards.clown].join(' ').toLowerCase();
            return !query || text.includes(query);
        });
    }
    const values = days.map(day => [
        day.display_date,
        `${day.teams.team1.join(', ')}  (${day.score.team1})`,
        `${day.teams.team2.join(', ')}  (${day.score.team2})`,
        day.games.map(game => `${game.type} ${game.team1_sets}-${game.team2_sets}`).join(' · ') || '—',
        day.awards.mvp || '—',
        day.awards.clown || '—',
        day.warnings.length ? 'Review' : '—',
    ]);
    renderTable(tableId, ['Date', 'Team 1', 'Team 2', 'Series results', 'MVP', 'Clown', 'Data check'], values);
}

function renderAwards() {
    const season = scopeFor('awards-season');
    const awards = state.data.awards[season] || { mvp: [], clown: [] };
    for (const kind of ['mvp', 'clown']) {
        const rows = awards[kind] || [];
        const chartRows = rows.slice(0, 10).reverse();
        drawChart(`${kind}-chart`, 'bar', { labels: chartRows.map(row => row.name), datasets: [{ label: 'Awards', data: chartRows.map(row => row.awards), backgroundColor: kind === 'mvp' ? COLORS.green : COLORS.orange, borderRadius: 5 }] }, horizontalOptions());
        renderTable(`${kind}-table`, ['Player', 'Awards', 'Awards per field day'], rows.map(row => [row.name, row.awards, pct(row.rate)]));
    }
}

function renderWarnings() {
    const banner = document.getElementById('quality-banner');
    const warnings = state.data.warnings || [];
    banner.replaceChildren();
    if (!warnings.length) { banner.hidden = true; return; }
    banner.hidden = false;
    const title = document.createElement('strong'); title.textContent = `${warnings.length} record${warnings.length === 1 ? '' : 's'} need a data check`;
    const list = document.createElement('ul');
    warnings.forEach(item => item.messages.forEach(message => {
        const li = document.createElement('li'); li.textContent = `${item.date} (${item.day_id}): ${message}`; list.append(li);
    }));
    banner.append(title, list);
}

function renderAll() {
    renderOverview(); renderPlayerStats(); renderRankings(); renderGameType(); renderChemistry(); renderHistoryTable(); renderAwards();
}

function horizontalOptions() {
    return { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { grid: { color: COLORS.grid } }, y: { grid: { display: false } } } };
}

function drawChart(canvasId, type, data, options = {}) {
    if (!window.Chart) return;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (state.charts[canvasId]) state.charts[canvasId].destroy();
    state.charts[canvasId] = new Chart(canvas, { type, data, options: { ...options, plugins: { legend: { display: type !== 'bar' || (data.datasets || []).length > 1 }, ...(options.plugins || {}) } } });
}

document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.nav-btn').forEach(button => button.addEventListener('click', () => {
        document.querySelectorAll('.nav-btn').forEach(item => item.classList.toggle('active', item === button));
        document.querySelectorAll('.view').forEach(view => view.classList.toggle('active', view.id === button.dataset.view));
    }));
    document.querySelectorAll('[data-go]').forEach(button => button.addEventListener('click', () => document.querySelector(`[data-view="${button.dataset.go}"]`)?.click()));
    for (const id of ['overview-season', 'players-season', 'rankings-season', 'game-season', 'chemistry-season', 'awards-season', 'history-season']) {
        document.getElementById(id).addEventListener('change', renderAll);
    }
    document.getElementById('chemistry-min').addEventListener('change', renderChemistry);
    document.getElementById('chemistry-search').addEventListener('input', renderChemistry);
    for (const id of ['history-player', 'history-search']) document.getElementById(id).addEventListener(id.endsWith('search') ? 'input' : 'change', () => renderHistoryTable());
    document.getElementById('refresh-button').addEventListener('click', loadDashboard);
    loadDashboard();
    window.setInterval(loadDashboard, 60_000);
});
