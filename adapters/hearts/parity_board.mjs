// The authors' leaderboard code over a results table, in Node: parity_board.mjs <table.csv>. Prints each run's overall score.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

globalThis.window = { Papa: createRequire(import.meta.url)('/board/papaparse.cjs') };
globalThis.fetch = async () => ({ ok: true, text: async () => readFileSync(process.argv[2], 'utf8') });
Number.prototype.toFixed = function () { return String(this.valueOf()); }; // all digits, not the two they show
const { loadLeaderboard } = await import('/board/leaderboard-data.js');
const { MODELS } = await import('/board/models.js');
const { data } = await loadLeaderboard();
const shown = Object.fromEntries(data.map((row) => [row.Model, Number(row['Overall Score'])]));
console.log(JSON.stringify(Object.fromEntries(Object.entries(MODELS).map(([key, model]) => [key, shown[model.displayName]]))));
