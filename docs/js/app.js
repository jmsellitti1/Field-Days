const state = { data: null, activeGameType: null, charts: {}, tableSorts: {}, eloSelectedPlayers: [] };
const ELO_COLORS = ['#2563eb', '#dc2626', '#059669', '#9333ea', '#d97706', '#0891b2', '#db2777', '#4f46e5', '#65a30d', '#c2410c', '#0f766e', '#a21caf', '#475569', '#b91c1c', '#1d4ed8'];
const GAME_NAMES = { "PK's": 'Penalty Kicks', 'Cross': 'Cross Game', 'P&F': 'Power & Finesse', 'A/D': 'Attack/Defense', "FK's": 'Free Kicks', 'SS': 'Short Side' };
const GAME_TYPE_ORDER = ["PK's", 'Cross', 'A/D', 'P&F', "FK's", 'SS'];

async function loadDashboard() {
    const status = document.getElementById('source-status');
    const button = document.getElementById('refresh-button');
    status.hidden = false;
    status.textContent = 'Loading Data…';
    button.disabled = true;
    try {
        const response = await fetch(`data/dashboard.json?refresh=${Date.now()}`, { cache: 'no-store' });
        if (!response.ok) throw new Error(`Data request failed (${response.status})`);
        const result = await response.json();
        if (result.error) throw new Error(result.error);
        state.data = result;
        initializeFilters();
        renderAll();
        renderWarnings();
        status.hidden = true;
    } catch (error) {
        status.textContent = 'Could Not Load the Data';
        const banner = document.getElementById('quality-banner');
        banner.hidden = false;
        banner.textContent = error.message;
    } finally {
        button.disabled = false;
    }
}

function initializeFilters() {
    const previousValues = new Map(
        [...document.querySelectorAll('.season-select, #overview-season, #history-player')]
            .map(select => [select.id, select.value]),
    );
    const previousGameType = state.activeGameType;
    const years = state.data.metadata.years || [];
    for (const select of document.querySelectorAll('.season-select')) {
        select.replaceChildren(new Option('All Time', 'all'));
        years.forEach(year => select.add(new Option(String(year), String(year))));
    }
    const overview = document.getElementById('overview-season');
    overview.replaceChildren(new Option('All Time', 'all'));
    years.forEach(year => overview.add(new Option(String(year), String(year))));
    const player = document.getElementById('history-player');
    player.replaceChildren(new Option('All Players', ''));
    state.data.metadata.players.forEach(name => player.add(new Option(name, name)));

    for (const [id, value] of previousValues) {
        const select = document.getElementById(id);
        if ([...select.options].some(option => option.value === value)) {
            select.value = value;
        }
    }

    const gameWrap = document.getElementById('game-type-buttons');
    gameWrap.replaceChildren();
    const types = orderedGameTypes(state.data.metadata.game_types || []);
    state.activeGameType = types.includes(previousGameType) ? previousGameType : types[0] || null;
    types.forEach(type => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = `choice-btn${type === state.activeGameType ? ' active' : ''}`;
        button.textContent = GAME_NAMES[type] || type;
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
function orderedGameTypes(types) {
    return types.slice().sort((left, right) => {
        const leftIndex = GAME_TYPE_ORDER.indexOf(left);
        const rightIndex = GAME_TYPE_ORDER.indexOf(right);
        return (leftIndex < 0 ? GAME_TYPE_ORDER.length : leftIndex) -
            (rightIndex < 0 ? GAME_TYPE_ORDER.length : rightIndex) ||
            left.localeCompare(right, undefined, { sensitivity: 'base' });
    });
}
function statPct(wins, losses, ties = 0) {
    const total = wins + losses + ties;
    return total ? `${((wins + ties / 2) / total * 100).toFixed(1)}%` : '—';
}
function pct(value) { return value === null || value === undefined ? '—' : `${(value * 100).toFixed(1)}%`; }
function asCell(text, className = '') { return { text: text === null || text === undefined ? '—' : String(text), className }; }

function applyTheme(theme, persist = true) {
    document.documentElement.dataset.theme = theme;
    if (persist) localStorage.setItem('field-days-theme', theme);
    const dark = theme === 'dark';
    const toggle = document.getElementById('theme-toggle');
    if (toggle) {
        const action = `Switch to ${dark ? 'light' : 'dark'} mode`;
        toggle.setAttribute('aria-label', action);
        toggle.title = action;
        document.getElementById('theme-icon').textContent = dark ? '☀' : '☾';
        document.getElementById('theme-label').textContent = dark ? 'Light' : 'Dark';
    }
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#131a23' : '#f3f4f1');
    if (state.data) renderAll();
}

function cssColor(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function renderTable(tableId, headers, rows, emptyText = 'No records for this selection.') {
    const table = document.getElementById(tableId);
    table.replaceChildren();
    const sort = state.tableSorts[tableId] || { column: -1, direction: 'asc' };
    const thead = document.createElement('thead');
    const headRow = document.createElement('tr');
    headers.forEach((label, index) => {
        const th = document.createElement('th');
        th.setAttribute('aria-sort', sort.column === index ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none');
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'sort-control';
        button.setAttribute('aria-label', `Sort by ${label}${sort.column === index ? (sort.direction === 'asc' ? ', ascending' : ', descending') : ''}`);
        const text = document.createElement('span'); text.textContent = label;
        const indicator = document.createElement('span'); indicator.className = 'sort-indicator'; indicator.textContent = sort.column === index ? (sort.direction === 'asc' ? '▲' : '▼') : '↕';
        button.append(text, indicator);
        button.addEventListener('click', () => {
            const next = state.tableSorts[tableId] || { column: -1, direction: 'asc' };
            state.tableSorts[tableId] = { column: index, direction: next.column === index && next.direction === 'asc' ? 'desc' : 'asc' };
            renderTable(tableId, headers, rows, emptyText);
        });
        th.append(button); headRow.append(th);
    });
    thead.append(headRow);
    table.append(thead);
    const tbody = document.createElement('tbody');
    if (!rows.length) {
        const tr = document.createElement('tr'); const td = document.createElement('td');
        td.colSpan = headers.length; td.textContent = emptyText; td.className = 'muted'; tr.append(td); tbody.append(tr);
    } else {
        const indexedRows = rows.map((row, index) => ({ row, index }));
        if (sort.column >= 0) indexedRows.sort((a, b) => {
            const left = cellText(a.row[sort.column]); const right = cellText(b.row[sort.column]);
            const comparison = compareCells(left, right) * (sort.direction === 'asc' ? 1 : -1);
            return comparison || a.index - b.index;
        });
        indexedRows.forEach(({ row }) => {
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

function cellText(value) { return String(value && typeof value === 'object' && 'text' in value ? value.text ?? '' : value ?? '').trim(); }
function compareCells(left, right) {
    const number = value => {
        const date = value.match(/^[A-Z][a-z]{2} \d{1,2}, \d{4}$/);
        if (date) return Date.parse(value);
        const percent = value.match(/^(-?\d+(?:\.\d+)?)%$/);
        if (percent) return Number(percent[1]);
        const record = value.match(/^(\d+)-(\d+)(?:-(\d+))?$/);
        if (record) return Number(record[1]) * 1e6 + Number(record[2]) * 1e3 + Number(record[3] || 0);
        if (value !== '' && Number.isFinite(Number(value))) return Number(value);
        return null;
    };
    const a = number(left), b = number(right);
    if (a !== null && b !== null) return a - b;
    return left.localeCompare(right, undefined, { numeric: true, sensitivity: 'base' });
}

function metricCard(label, value, meta, navigation = null) {
    const card = document.createElement('article');
    card.className = navigation ? 'metric-card navigable-metric-card' : 'metric-card';
    if (navigation) {
        const header = document.createElement('div');
        header.className = 'metric-card-header';
        const name = document.createElement('div');
        name.className = 'metric-label';
        name.textContent = label;
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'text-button';
        button.dataset.go = navigation.view;
        button.textContent = navigation.label;
        header.append(name, button);
        card.append(header);
    } else {
        const name = document.createElement('div');
        name.className = 'metric-label';
        name.textContent = label;
        card.append(name);
    }
    const number = document.createElement('div'); number.className = 'metric-value'; number.textContent = value;
    const note = document.createElement('div'); note.className = 'metric-meta'; note.textContent = meta;
    card.append(number, note);
    return card;
}

function awardsOverviewCard(mvp, clown) {
    const card = document.createElement('article');
    card.className = 'metric-card awards-metric-card';
    const header = document.createElement('div');
    header.className = 'metric-card-header';
    const name = document.createElement('div');
    name.className = 'metric-label';
    name.textContent = 'Top Awards';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'text-button';
    button.dataset.go = 'awards';
    button.textContent = 'All Awards →';
    header.append(name, button);
    const lines = document.createElement('div');
    lines.className = 'award-lines';
    const mvpLine = document.createElement('div');
    mvpLine.textContent = mvp
        ? `MVP: ${mvp.name} (${mvp.awards}, ${(mvp.rate * 100).toFixed(1)}% of all days)`
        : 'MVP: —';
    const clownLine = document.createElement('div');
    clownLine.textContent = clown
        ? `Clown: ${clown.name} (${clown.awards}, ${(clown.rate * 100).toFixed(1)}% of all days)`
        : 'Clown: —';
    lines.append(mvpLine, clownLine);
    card.append(header, lines);
    return card;
}

function pairGameStats(pair, season) {
    let wins = 0;
    let losses = 0;
    const days = season === 'all'
        ? state.data.days
        : state.data.days.filter(day => String(day.year) === season);
    for (const day of days) {
        const team1 = day.teams.team1;
        const team2 = day.teams.team2;
        const pairOnTeam1 = team1.includes(pair.player1) && team1.includes(pair.player2);
        const pairOnTeam2 = team2.includes(pair.player1) && team2.includes(pair.player2);
        if (!pairOnTeam1 && !pairOnTeam2) continue;
        for (const game of day.games) {
            if (!game.winner) continue;
            if (pairOnTeam1) {
                wins += game.winner === 1;
                losses += game.winner === 2;
            } else {
                wins += game.winner === 2;
                losses += game.winner === 1;
            }
        }
    }
    const total = wins + losses;
    return {
        games_record: `${wins}-${losses}`,
        games_pct: total ? wins / total : null,
    };
}

function renderBestDuos(season) {
    const container = document.getElementById('best-duos-list');
    container.replaceChildren();
    const pairs = (state.data.chemistry[season] || [])
        .filter(pair => pair.days_together >= 3)
        .map(pair => ({
            ...pair,
            ...pairGameStats(pair, season),
        }))
        .filter(pair => pair.games_pct !== null)
        .sort((left, right) =>
            ((right.win_pct || 0) + (right.games_pct || 0)) -
            ((left.win_pct || 0) + (left.games_pct || 0)) ||
            (right.days_together - left.days_together) ||
            `${left.player1} ${left.player2}`.localeCompare(`${right.player1} ${right.player2}`)
        )
        .slice(0, 5);
    if (!pairs.length) {
        const empty = document.createElement('div');
        empty.className = 'duo-empty';
        empty.textContent = 'No pairs have 3+ days together.';
        container.append(empty);
        return;
    }
    pairs.forEach((pair, index) => {
        const row = document.createElement('div');
        row.className = 'duo-row';
        const rank = document.createElement('span');
        rank.className = 'duo-rank';
        rank.textContent = index + 1;
        const names = document.createElement('div');
        names.className = 'duo-names';
        const nameText = document.createElement('span');
        nameText.textContent = `${pair.player1} & ${pair.player2}`;
        const percentages = document.createElement('span');
        percentages.className = 'duo-percentages';
        percentages.textContent = `${pair.days_together} Days · Day ${(pair.win_pct * 100).toFixed(1)}% · Game ${(pair.games_pct * 100).toFixed(1)}%`;
        names.append(nameText, percentages);
        row.append(rank, names);
        container.append(row);
    });
}

function topChartRows(rows, value, limit = rows.length) {
    return rows.slice()
        .sort((left, right) =>
            (value(right) ?? 0) - (value(left) ?? 0) ||
            left.name.localeCompare(right.name, undefined, { sensitivity: 'base' })
        )
        .slice(0, limit);
}

function renderOverview() {
    const season = scopeFor('overview-season');
    const days = season === 'all' ? state.data.days : state.data.days.filter(day => String(day.year) === season);
    const playerCount = new Set(days.flatMap(day => [...day.teams.team1, ...day.teams.team2])).size;
    const gameEntries = days.reduce((sum, day) => sum + day.games.length, 0);
    const scopedAwards = state.data.awards[season] || state.data.awards.all;
    const metrics = document.getElementById('overview-metrics'); metrics.replaceChildren(
        metricCard('Field Days', days.length, season === 'all' ? 'All Recorded Seasons' : `${season} Season`),
        metricCard('Game Entries', gameEntries, 'Across Selected Field Days', { view: 'game-types', label: 'Game Types →' }),
        metricCard('Players', playerCount, 'Unique Players in This Period', { view: 'players', label: 'Player Stats →' }),
        awardsOverviewCard(scopedAwards.mvp?.[0], scopedAwards.clown?.[0]),
    );
    const rankings = topChartRows(state.data.rankings[season] || [], row => row.score, 8);
    drawChart('overview-elo-chart', 'bar', { labels: rankings.map(row => row.name), datasets: [{ label: 'Elo', data: rankings.map(row => row.score), backgroundColor: cssColor('--chart-primary'), borderRadius: 4 }] }, horizontalOptions());
    renderBestDuos(season);
    renderHistoryTable('recent-table', days.slice().sort((a, b) => b.date.localeCompare(a.date) || b.excel_row - a.excel_row).slice(0, 5));
}

function renderPlayerStats() {
    const rows = scoped('stats', 'players-season');
    const types = orderedGameTypes(state.data.metadata.game_types);
    const headers = ['Player', 'Days', 'Days %', 'Games', 'Games %', ...types.flatMap(type => [`${type}`, `${type} %`]), 'MVP', 'Clown'];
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
    const allRows = scoped('rankings', 'rankings-season');
    const rows = document.getElementById('elo-qualified-only').checked
        ? allRows.filter(row => row.days_played >= 5)
        : allRows;
    renderTable('rankings-table', ['Rank', 'Player', 'Elo rating', 'Average Opponent Elo', 'Field Days', 'Record', 'Day %', 'Game %', 'MVP', 'Clown'], rows.map(row => [row.rank, row.name, Math.round(row.score), row.average_opponent_rating, row.days_played, row.day_record, `${row.day_pct.toFixed(1)}%`, `${row.game_pct.toFixed(1)}%`, row.mvp, row.clown]));
    const available = new Set(rows.map(row => row.name));
    state.eloSelectedPlayers = state.eloSelectedPlayers.filter(name => available.has(name));
    const chartRows = topChartRows(rows, row => row.score);
    const labels = chartRows.map(row => row.name);
    const chartWrap = document.querySelector('#elo-chart').parentElement;
    chartWrap.style.height = `${Math.max(360, chartRows.length * 30)}px`;
    drawChart('elo-chart', 'bar', { labels, datasets: [{ label: 'Elo rating', data: chartRows.map(row => row.score), backgroundColor: chartRows.map(row => state.eloSelectedPlayers.includes(row.name) ? cssColor('--chart-selected') : cssColor('--chart-primary')), borderRadius: 4 }] }, {
        ...horizontalOptions(),
        onClick: (_event, activeElements, chart) => {
            if (!activeElements.length) return;
            const name = chart.data.labels[activeElements[0].index];
            state.eloSelectedPlayers = state.eloSelectedPlayers.includes(name) ? state.eloSelectedPlayers.filter(item => item !== name) : [...state.eloSelectedPlayers, name];
            renderRankings();
        },
        onHover: (event, activeElements) => { if (event.native?.target) event.native.target.style.cursor = activeElements.length ? 'pointer' : 'default'; },
    });
    renderEloHistory(rows);
}

function renderEloHistory(rows) {
    const title = document.getElementById('elo-history-title');
    const selected = state.eloSelectedPlayers.map(name => rows.find(row => row.name === name)).filter(Boolean);
    title.textContent = selected.length ? `${selected.length} player${selected.length === 1 ? '' : 's'} selected` : 'Select players from the chart above';
    const points = new Map(selected.flatMap(player => player.history).map(point => [point.day_id, point]));
    const orderedPoints = [...points.values()].sort((left, right) => left.day - right.day);
    const dayIds = orderedPoints.map(point => point.day_id);
    const datasets = selected.map(player => {
        const byDay = new Map(player.history.map(point => [point.day_id, point.rating]));
        const color = ELO_COLORS[state.data.metadata.players.indexOf(player.name) % ELO_COLORS.length];
        return { label: player.name, data: dayIds.map(dayId => byDay.get(dayId) ?? null), borderColor: color, backgroundColor: color, tension: 0.22, pointRadius: 2.5, spanGaps: true };
    });
    drawChart('elo-history-chart', 'line', { labels: orderedPoints.map(point => point.date), datasets }, { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: true, position: 'bottom' } }, scales: { x: { grid: { display: false } }, y: { grid: { color: cssColor('--chart-grid') } } } });
}

function typeKey(type) { return type.toLowerCase().replace(/[^a-z0-9]/g, ''); }
function renderGameType() {
    const type = state.activeGameType;
    const threshold = type === "PK's" || type === 'Cross' ? 10 : 5;
    document.getElementById('qualified-only-label').textContent = `${threshold}+ Games Only`;
    const allPlayers = (scoped('game_types', 'game-season').find(item => item.type === type)?.players) || [];
    const players = document.getElementById('qualified-only').checked
        ? allPlayers.filter(row => row.games >= threshold)
        : allPlayers;
    renderTable('game-table', ['Player', 'Games', 'Overall Record', 'Win %', 'Matchups', 'Matchup Record', 'Matchup %'], players.map(row => [row.name, row.games, row.overall_record, pct(row.win_pct), row.matchups, row.matchup_record, pct(row.matchup_pct)]));
    const top = topChartRows(players, row => row.win_pct);
    document.querySelector('#game-chart').parentElement.style.height = `${Math.max(260, top.length * 30)}px`;
    drawChart('game-chart', 'bar', { labels: top.map(row => row.name), datasets: [{ label: `${GAME_NAMES[type] || type || 'Game'} win %`, data: top.map(row => row.win_pct === null ? 0 : row.win_pct * 100), backgroundColor: cssColor('--chart-highlight'), borderRadius: 4 }] }, { ...horizontalOptions(), scales: { ...horizontalOptions().scales, x: { ...horizontalOptions().scales.x, max: 100, ticks: { callback: value => `${value}%` } } } });
}

function renderChemistry() {
    const min = Number(document.getElementById('chemistry-min').value || 1);
    const query = document.getElementById('chemistry-search').value.trim().toLowerCase();
    const season = scopeFor('chemistry-season');
    const rows = scoped('chemistry', 'chemistry-season')
        .filter(row => row.days_together >= min && (!query || row.player1.toLowerCase().includes(query) || row.player2.toLowerCase().includes(query)))
        .map(row => ({ ...row, ...pairGameStats(row, season) }));
    renderTable('chemistry-table', ['Player 1', 'Player 2', 'Days', 'Days Record', 'Days Win %', 'Games Record', 'Games Win %', 'Share of P1 Days', 'Share of P2 Days'], rows.map(row => [row.player1, row.player2, row.days_together, row.record, pct(row.win_pct), row.games_record, pct(row.games_pct), pct(row.share_player1_days), pct(row.share_player2_days)]));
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
        day.games.map(game => `${game.type} ${game.team1_score}-${game.team2_score}`).join(' · ') || '—',
        day.awards.mvp || '—',
        day.awards.clown || '—',
    ]);
    renderTable(tableId, ['Date', 'Team 1', 'Team 2', 'Game results', 'MVP', 'Clown'], values);
}

function renderAwards() {
    const season = scopeFor('awards-season');
    const awards = state.data.awards[season] || { mvp: [], clown: [] };
    for (const kind of ['mvp', 'clown']) {
        const rows = awards[kind] || [];
        const chartRows = topChartRows(rows, row => row.awards, 10);
        drawChart(`${kind}-chart`, 'bar', { labels: chartRows.map(row => row.name), datasets: [{ label: 'Awards', data: chartRows.map(row => row.awards), backgroundColor: kind === 'mvp' ? cssColor('--chart-primary') : cssColor('--chart-highlight'), borderRadius: 4 }] }, {
            ...horizontalOptions(),
            scales: { ...horizontalOptions().scales, x: { ...horizontalOptions().scales.x, ticks: { precision: 0, stepSize: 1 } } },
        });
        renderTable(`${kind}-table`, ['Player', 'Awards', 'Award %'], rows.map(row => [row.name, row.awards, pct(row.rate)]));
    }
}

function renderWarnings() {
    const banner = document.getElementById('quality-banner');
    const warnings = state.data.warnings || [];
    banner.replaceChildren();
    if (!warnings.length) { banner.hidden = true; return; }
    banner.hidden = false;
    const title = document.createElement('strong'); title.textContent = `${warnings.length} Record${warnings.length === 1 ? '' : 's'} Need a Data Check`;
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
    return { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { grid: { color: cssColor('--chart-grid') } }, y: { grid: { display: false } } } };
}

function drawChart(canvasId, type, data, options = {}) {
    if (!window.Chart) return;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (state.charts[canvasId]) state.charts[canvasId].destroy();
    Chart.defaults.color = cssColor('--muted');
    Chart.defaults.borderColor = cssColor('--chart-grid');
    state.charts[canvasId] = new Chart(canvas, { type, data, options: { ...options, plugins: { legend: { display: type !== 'bar' || (data.datasets || []).length > 1 }, ...(options.plugins || {}) } } });
}

document.addEventListener('DOMContentLoaded', () => {
    const savedTheme = localStorage.getItem('field-days-theme');
    const initialTheme = savedTheme || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    applyTheme(initialTheme, false);
    document.getElementById('theme-toggle').addEventListener('click', () => {
        applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
    });
    document.querySelectorAll('.nav-btn').forEach(button => button.addEventListener('click', () => {
        document.querySelectorAll('.nav-btn').forEach(item => item.classList.toggle('active', item === button));
        document.querySelectorAll('.view').forEach(view => view.classList.toggle('active', view.id === button.dataset.view));
    }));
    document.addEventListener('click', event => {
        const button = event.target.closest('[data-go]');
        if (button) document.querySelector(`[data-view="${button.dataset.go}"]`)?.click();
    });
    for (const id of ['overview-season', 'players-season', 'rankings-season', 'game-season', 'chemistry-season', 'awards-season', 'history-season']) {
        document.getElementById(id).addEventListener('change', renderAll);
    }
    document.getElementById('elo-select-all').addEventListener('click', () => {
        const rows = scoped('rankings', 'rankings-season');
        state.eloSelectedPlayers = (document.getElementById('elo-qualified-only').checked
            ? rows.filter(row => row.days_played >= 5)
            : rows).map(row => row.name);
        renderRankings();
    });
    document.getElementById('elo-deselect-all').addEventListener('click', () => {
        state.eloSelectedPlayers = [];
        renderRankings();
    });
    document.getElementById('chemistry-min').addEventListener('change', renderChemistry);
    document.getElementById('chemistry-search').addEventListener('input', renderChemistry);
    document.getElementById('qualified-only').addEventListener('change', renderGameType);
    document.getElementById('elo-qualified-only').addEventListener('change', renderRankings);
    for (const id of ['history-player', 'history-search']) document.getElementById(id).addEventListener(id.endsWith('search') ? 'input' : 'change', () => renderHistoryTable());
    document.getElementById('refresh-button').addEventListener('click', loadDashboard);
    loadDashboard();
    window.setInterval(loadDashboard, 60_000);
});
