// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Preserve Python cache isolation in the existing later hosted-CI step without
// changing the workflow file or running the Python suites twice.
import assert from 'node:assert/strict';
import {open} from 'node:fs/promises';
import {constants} from 'node:fs';
import {isAbsolute} from 'node:path';
export const PYTHON_CI_ENVIRONMENT=Object.freeze({
 PYTHONDONTWRITEBYTECODE:'1',
 PYTHONPYCACHEPREFIX:'/proc/ambient-room-no-bytecode',
});
export async function configurePythonCiEnvironment(env=process.env){
 if(env.GITHUB_ACTIONS!=='true')return false;
 assert(isAbsolute(env.GITHUB_ENV??''),'Hosted CI environment file required');
 const file=await open(env.GITHUB_ENV,constants.O_WRONLY|constants.O_APPEND|constants.O_NOFOLLOW);
 try{
  const stat=await file.stat();assert(stat.isFile()&&stat.uid===process.getuid());
  await file.writeFile(Object.entries(PYTHON_CI_ENVIRONMENT).map(([k,v])=>k+'='+v+'\n').join(''));
 }finally{await file.close();}
 return true;
}
