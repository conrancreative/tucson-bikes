import {defineConfig} from 'vite'
import tailwind from '@tailwindcss/vite'
import {resolve} from 'node:path'
import {copyFileSync, mkdirSync} from 'node:fs'
import {spawn} from 'node:child_process'
import {refreshTugo} from './deploy/cloudflare/tugo.mjs'

// Start the private local API only for dev/preview. Never ship database settings to Vite.
function localAPI(server) {
  const api=spawn('.venv/bin/python',['-u','preview_server.py','--vite'],{
    stdio:['ignore','pipe','inherit'],
    // Never inherit a hosted research target from a developer's .env.
    env:{...process.env,RESEARCH_ENVIRONMENT:'local',RESEARCH_DATABASE_URL:''}
  })
  const ready=new Promise(resolve=>{
    api.stdout.on('data',data=>{
      const port=String(data).match(/VITE_API=(\d+)/)
      if(port)resolve(port[1])
    })
    api.on('error',()=>resolve(null))
    api.on('exit',()=>resolve(null))
  })
  const stop=()=>api.kill()
  process.once('exit',stop)
  server.httpServer.once('close',()=>{stop();process.off('exit',stop)})
  let stations,refresh
  server.middlewares.use(async(req,res,next)=>{
    const path=req.url.split('?')[0]
    if(path==='/tugo'){
      try{
        if(!stations||Date.now()-Date.parse(stations.captured_at)>3600000){
          refresh??=refreshTugo({TUGO_DATA:{put:async(_,value)=>{stations=JSON.parse(value)}}}).finally(()=>refresh=null)
          await refresh
        }
        res.setHeader('Content-Type','application/json')
        return res.end(JSON.stringify(stations))
      }catch{res.statusCode=503;return res.end()}
    }
    if(!['/route','/api/bike-routes','/api/product-feedback','/api/product-events','/api/route-methodology'].includes(path))return next()
    const port=await ready
    if(!port){res.statusCode=503;return res.end()}
    if(req.headers.origin && req.headers.origin!=='http://'+req.headers.host){res.statusCode=403;return res.end()}
    const {request}=await import('node:http')
    const upstream=request({hostname:'127.0.0.1',port,path,method:req.method,
      headers:{...req.headers,origin:'http://localhost:8000'}},r=>{res.writeHead(r.statusCode,r.headers);r.pipe(res)})
    upstream.on('error',()=>{res.statusCode=503;res.end()})
    req.pipe(upstream)
  })
}
const shared=['quiet-basemap.js','shared/common.js']
const beta=['analytics-config.js','product-usage.js','product-feedback.js']
const pages=['index.html','routes/index.html','routes/methodology/index.html']
export default defineConfig({
  root:'web',publicDir:false,
  plugins:[tailwind(),{name:'tucson-local',configureServer:localAPI,configurePreviewServer:localAPI,
    transformIndexHtml(_,ctx){
      return [...shared,...(ctx.path.startsWith('/routes/')?beta:[])].map(file=>({
        tag:'script',attrs:{src:'/'+file},injectTo:'body'
      }))
    },
    writeBundle(){
      for(const file of [...shared,...beta,'feedback-questions.json','robots.txt','sitemap.xml','og-image.png','_headers']){
        mkdirSync('dist/shared',{recursive:true})
        copyFileSync('web/'+file,'dist/'+file)
      }
    }}],
  build:{manifest:true,outDir:'../dist',emptyOutDir:true,rollupOptions:{input:pages.map(p=>resolve('web',p))}},
})
