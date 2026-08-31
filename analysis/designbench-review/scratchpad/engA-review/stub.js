// Minimal Sheets stub. IT SHARES engC's LIMITATION BY CONSTRUCTION: it models the API as
// I understand it. I use it ONLY for pure-JS logic (de-dupe order, key collision, control
// flow). Anything depending on real Sheets semantics -- getLastRow() after clearContents,
// latency, quota, the 6-minute limit, ACAO on error responses -- is NOT tested here and is
// reported as unverifiable.
function makeSheet(name) {
  return {
    name: name, data: [], calls: [],
    _bump: function (r, c) { while (this.data.length < r) this.data.push([]);
      var row = this.data[r-1]; while (row.length < c) row.push(''); },
    getLastRow: function () { this.calls.push('getLastRow');
      var last = 0;
      for (var i = 0; i < this.data.length; i++)
        if ((this.data[i]||[]).some(function (v) { return v !== '' && v != null; })) last = i+1;
      return last; },
    getLastColumn: function () { this.calls.push('getLastColumn');
      var m = 0; for (var i=0;i<this.data.length;i++) m = Math.max(m,(this.data[i]||[]).length); return m; },
    setFrozenRows: function () { this.calls.push('setFrozenRows'); },
    getRange: function (r, c, nr, nc) {
      var sh = this;
      return {
        setValues: function (v) { sh.calls.push('setValues:'+v.length+'x'+(v[0]||[]).length);
          if (sh._throwOnSetValues) throw new Error(sh._throwOnSetValues);
          for (var i=0;i<v.length;i++){ sh._bump(r+i, c+nc-1);
            for (var j=0;j<v[i].length;j++) sh.data[r+i-1][c+j-1]=v[i][j]; } return this; },
        getValues: function () { sh.calls.push('getValues:'+nr+'x'+nc);
          var out=[]; for(var i=0;i<nr;i++){ var row=sh.data[r+i-1]||[]; var o=[];
            for(var j=0;j<nc;j++) o.push(row[c+j-1]===undefined?'':row[c+j-1]); out.push(o);} return out; },
        clearContents: function () { sh.calls.push('clearContents:'+nr+'x'+nc);
          if (sh._throwOnClear) throw new Error(sh._throwOnClear);
          for(var i=0;i<nr;i++){ var row=sh.data[r+i-1]; if(!row) continue;
            for(var j=0;j<nc;j++) if (row[c+j-1]!==undefined) row[c+j-1]=''; } return this; }
      };
    }
  };
}
function makeEnv(opts) {
  opts = opts || {};
  var sheets = {};
  var ss = {
    getName: function(){return 'stub';}, getId: function(){return 'sid';},
    getSpreadsheetTimeZone: function(){return 'UTC';},
    getSheetByName: function (n) { return sheets[n] || null; },
    insertSheet: function (n) { sheets[n] = makeSheet(n); return sheets[n]; }
  };
  var props = {};
  var g = {
    __sheets: sheets, __flushes: 0, __lock: {held:false, tries:0},
    SpreadsheetApp: { getActiveSpreadsheet: function(){return ss;},
                      flush: function(){ g.__flushes++; } },
    LockService: { getScriptLock: function () { return {
      tryLock: function (ms) { g.__lock.tries++;
        if (opts.lockBusy) return false; g.__lock.held = true; return true; },
      releaseLock: function () { g.__lock.held = false; } }; } },
    PropertiesService: { getScriptProperties: function () { return {
      getProperty: function (k) { return props[k] === undefined ? null : props[k]; },
      setProperty: function (k, v) { if (opts.propsReadonly) throw new Error('props locked');
                                     props[k] = v; },
      deleteProperty: function (k) { delete props[k]; } }; } },
    Utilities: { getUuid: function () { return 'uuuuuuuu-1111-2222-3333-444444444444'; } },
    ContentService: { MimeType: { JSON: 'json' },
      createTextOutput: function (s) { return { _s: s, getContent: function(){return s;},
        setMimeType: function () { return this; } }; } },
    Logger: { log: function(){} },
    __props: props
  };
  return g;
}
module.exports = { makeSheet: makeSheet, makeEnv: makeEnv };
