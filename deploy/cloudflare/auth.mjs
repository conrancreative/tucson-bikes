import { SignJWT, jwtVerify, createRemoteJWKSet } from 'jose';
const encoder=new TextEncoder();
export const HOST='beta.thomaspconran.com';
const age=7*24*3600;
export async function samePassword(a,b){
 const [x,y]=await Promise.all([a,b].map(v=>crypto.subtle.digest('SHA-256',encoder.encode(v))));
 const left=new Uint8Array(x),right=new Uint8Array(y);let difference=0;
 for(let i=0;i<left.length;i++)difference|=left[i]^right[i];
 return difference===0;
}
export async function session(secret){
 if(!secret||secret.length<32)throw Error('Session configuration missing');
 return new SignJWT({scope:'tester'}).setProtectedHeader({alg:'HS256'}).setIssuer(HOST).setAudience('tucson-bikes-beta').setIssuedAt().setExpirationTime(Math.floor(Date.now()/1000)+age).sign(encoder.encode(secret));
}
export async function tester(request,secret){
 if(!secret||secret.length<32)return false;
 const token=request.headers.get('Cookie')?.split(';').map(v=>v.trim()).find(v=>v.startsWith('__Host-beta='))?.slice(12);
 if(!token)return false;
 try{
  const {payload}=await jwtVerify(token,encoder.encode(secret),{issuer:HOST,audience:'tucson-bikes-beta',algorithms:['HS256']});
  return payload.scope==='tester';
 }catch{return false;}
}
const keysets=new Map();
export async function owner(request,env){
 if(!env.ACCESS_TEAM_DOMAIN||!env.ACCESS_AUD||!env.ADMIN_EMAIL)return false;
 const token=request.headers.get('Cf-Access-Jwt-Assertion');
 if(!token)return false;
 const issuer='https://'+env.ACCESS_TEAM_DOMAIN;
 try{
  let keys=keysets.get(issuer);
  if(!keys){keys=createRemoteJWKSet(new URL(issuer+'/cdn-cgi/access/certs'));keysets.set(issuer,keys);}
  const {payload}=await jwtVerify(token,keys,{issuer,audience:env.ACCESS_AUD,algorithms:['RS256']});
  return typeof payload.email==='string'&&payload.email.toLowerCase()===env.ADMIN_EMAIL.toLowerCase();
 }catch{return false;}
}
export function cookie(token){return '__Host-beta='+token+'; Secure; HttpOnly; SameSite=Lax; Path=/; Max-Age='+age;}
