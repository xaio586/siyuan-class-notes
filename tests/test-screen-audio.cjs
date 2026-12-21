// Exercise the real polling loop with a virtual clock, without contacting the LMS.
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../assets/batch.html'), 'utf8');
const start = html.indexOf('async function connectOne');
const code = html.slice(start, html.indexOf("$('start').onclick", start));
async function run(source) {
  let now = 1000;
  const steps = [];
  const ctx = {
    Date: {now: () => now}, sleep: async ms => { now += ms; },
    selected: new Set(), $: () => ({}),
    ext: async a => a === 'poll' ? {media: source(now)} : {},
    post: async (_, d) => steps.push(d.action || Object.keys(d.media).sort().join('+'))
  };
  await vm.runInNewContext(code + '\nconnectOne({id:"42"})', ctx);
  return steps;
}
(async () => {
  assert.deepEqual(await run(() => ({computer:'c'})), ['claim','computer','ready']);
  assert.deepEqual(await run(() => ({teacher:'t'})), ['claim','teacher','ready']);
  assert.deepEqual(await run(t => t < 35000 ? {computer:'c'} : {teacher:'t'}),
                   ['claim','computer+teacher','ready']);
  assert.deepEqual(await run(() => ({})), ['claim','failed']);
  console.log('PASS: computer only, teacher only, late arrival, no media');
})();
