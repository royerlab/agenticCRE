const fs = require('fs'), vm = require('vm');
const { makeEnv } = require('./stub.js');
const SRC = fs.readFileSync('/hpc/projects/data.science/yangjoon.kim/github_repos/'
  + 'agenticCRE-cre-designbench/analysis/designbench-review/designbench-prototype/'
  + 'apps-script-endpoint.gs', 'utf8');
// Load the REAL shipped file, not a reimplementation of it.
module.exports = function load(opts, mutate) {
  const env = makeEnv(opts);
  const ctx = vm.createContext(env);
  vm.runInContext(mutate ? mutate(SRC) : SRC, ctx);
  env.__ctx = ctx;
  env.call = (fn, arg) => vm.runInContext(fn, ctx)(arg);
  env.post = (body) => JSON.parse(env.call('doPost', { postData: { contents: JSON.stringify(body) } })._s);
  env.get  = () => JSON.parse(env.call('doGet')._s);
  return env;
};
