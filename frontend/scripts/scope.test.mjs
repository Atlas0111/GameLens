import test from 'node:test';
import assert from 'node:assert/strict';
import {caseScopes,pilotScopes,scope} from '../src/preview/scope.mjs';
test('only explicitly supported local chart scopes are selected',()=>{
 assert.equal(scope('','case',caseScopes),'ALL');
 for(const c of caseScopes)assert.equal(scope('?case='+c,'case',caseScopes),c);
 for(const d of pilotScopes)assert.equal(scope('?domain='+d,'domain',pilotScopes),d);
 for(const s of ['?case=C99','?case=','?case=C01&case=C02','?case=../../secret','?case=all','?case=%ZZ'])assert.equal(scope(s,'case',caseScopes),null);
 assert.equal(scope('?domain=M03','domain',pilotScopes),null);
});
