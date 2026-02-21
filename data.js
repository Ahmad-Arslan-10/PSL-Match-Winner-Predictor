// Sample illustrative PSL data. Replace/extend with live sources when ready.
// Teams, players, venues, matches, and historical performance series.

/** @typedef {{ id: string, name: string, short: string, colors: string[], wins: number, losses: number, recentForm: ("W"|"L")[], rating: number }} Team */
/** @typedef {{ id: string, name: string, teamId: string, role: "Batter"|"Bowler"|"All-rounder"|"Keeper", battingSR: number, battingAvg: number, wickets: number, econ: number, recentForm: number[] }} Player */
/** @typedef {{ id: string, name: string, city: string, favors: "bat"|"bowl"|"neutral" }} Venue */
/** @typedef {{ id: string, date: string, teamA: string, teamB: string, venueId: string }} Match */

/** @type {Team[]} */
const TEAMS = [
	{ id: 'lq', name: 'Lahore Qalandars', short: 'LQ', colors: ['#22c55e', '#14532d'], wins: 8, losses: 4, recentForm: ['W','W','L','W','W'], rating: 86 },
	{ id: 'kk', name: 'Karachi Kings', short: 'KK', colors: ['#3b82f6', '#1e3a8a'], wins: 6, losses: 6, recentForm: ['L','W','W','L','W'], rating: 74 },
	{ id: 'iu', name: 'Islamabad United', short: 'IU', colors: ['#ef4444', '#7f1d1d'], wins: 7, losses: 5, recentForm: ['W','L','W','W','L'], rating: 80 },
	{ id: 'pz', name: 'Peshawar Zalmi', short: 'PZ', colors: ['#f59e0b', '#78350f'], wins: 7, losses: 5, recentForm: ['W','W','W','L','L'], rating: 79 },
	{ id: 'ms', name: 'Multan Sultans', short: 'MS', colors: ['#22d3ee', '#0e7490'], wins: 9, losses: 3, recentForm: ['W','W','L','W','W'], rating: 88 },
	{ id: 'qg', name: 'Quetta Gladiators', short: 'QG', colors: ['#a78bfa', '#4c1d95'], wins: 5, losses: 7, recentForm: ['L','L','W','L','W'], rating: 70 },
];

/** @type {Player[]} */
const PLAYERS = [
	{ id: 'p1', name: 'Fakhar Zaman', teamId: 'lq', role: 'Batter', battingSR: 145, battingAvg: 34.5, wickets: 0, econ: 0, recentForm: [70, 5, 46, 28, 90] },
	{ id: 'p2', name: 'Shaheen Afridi', teamId: 'lq', role: 'Bowler', battingSR: 120, battingAvg: 12, wickets: 18, econ: 7.3, recentForm: [2, 3, 1, 4, 2] },
	{ id: 'p3', name: 'Babar Azam', teamId: 'pz', role: 'Batter', battingSR: 138, battingAvg: 44.1, wickets: 0, econ: 0, recentForm: [65, 44, 100, 22, 55] },
	{ id: 'p4', name: 'Shadab Khan', teamId: 'iu', role: 'All-rounder', battingSR: 150, battingAvg: 28.9, wickets: 12, econ: 7.8, recentForm: [35, 2, 40, 1, 25] },
	{ id: 'p5', name: 'Rilee Rossouw', teamId: 'ms', role: 'Batter', battingSR: 160, battingAvg: 36.7, wickets: 0, econ: 0, recentForm: [30, 80, 10, 65, 48] },
	{ id: 'p6', name: 'Mohammad Amir', teamId: 'kk', role: 'Bowler', battingSR: 100, battingAvg: 10, wickets: 15, econ: 7.2, recentForm: [1, 2, 3, 2, 1] },
	{ id: 'p7', name: 'Jason Roy', teamId: 'qg', role: 'Batter', battingSR: 155, battingAvg: 31.2, wickets: 0, econ: 0, recentForm: [10, 8, 65, 42, 12] },
];

/** @type {Venue[]} */
const VENUES = [
	{ id: 'lahore', name: 'Gaddafi Stadium', city: 'Lahore', favors: 'bat' },
	{ id: 'karachi', name: 'National Bank Stadium', city: 'Karachi', favors: 'bat' },
	{ id: 'multan', name: 'Multan Cricket Stadium', city: 'Multan', favors: 'bowl' },
	{ id: 'rawalpindi', name: 'Pindi Club Ground', city: 'Rawalpindi', favors: 'neutral' },
];

/** @type {Match[]} */
const UPCOMING_MATCHES = [
	{ id: 'm1', date: '2025-10-05T19:00:00+05:00', teamA: 'lq', teamB: 'ms', venueId: 'lahore' },
	{ id: 'm2', date: '2025-10-07T19:00:00+05:00', teamA: 'kk', teamB: 'iu', venueId: 'karachi' },
	{ id: 'm3', date: '2025-10-10T19:00:00+05:00', teamA: 'qg', teamB: 'pz', venueId: 'multan' },
];

// Historical team rating over time (simplified)
const HISTORY_SERIES = {
	labels: ['2021', '2022', '2023', '2024', '2025'],
	series: {
		lq: [68, 72, 85, 90, 86],
		kk: [70, 66, 72, 74, 74],
		iu: [78, 76, 79, 82, 80],
		pz: [74, 77, 78, 81, 79],
		ms: [75, 83, 90, 92, 88],
		qg: [65, 60, 66, 69, 70],
	}
};

// Export to window for simplicity
window.__DATA__ = { TEAMS, PLAYERS, VENUES, UPCOMING_MATCHES, HISTORY_SERIES };

