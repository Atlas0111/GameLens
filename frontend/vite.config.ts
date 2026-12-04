import {defineConfig} from 'vite';
import {verifyModules} from './scripts/production-guard.mjs';
// Inspect rendered module graph before writing a build. Dead dev-only imports are not published.
export default defineConfig({
 build:{sourcemap:false,emptyOutDir:true},
 plugins:[{name:'public-module-allowlist',apply:'build',generateBundle(_options,bundle){
   verifyModules(Object.values(bundle).filter(x=>x.type==='chunk'));
 }}]
});
