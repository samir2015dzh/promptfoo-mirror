from pathlib import Path
import re,sys,os,subprocess
checkout=Path.cwd()
consumer=Path(os.environ['RUNNER_TEMP'])/'transformers-consumer'
diagnostic="npm install promptfoo @huggingface/transformers@^4.0.0"
global_hint="npm install -g promptfoo @huggingface/transformers@^4.0.0"
def move_resolution(s):
 pat=r"(async function loadTransformers\(\)[^\n]+\{\n)(\s*try \{\n)(\s*const entryPoint = .*?\.resolve\([^\n]*?transformers[^\n]*?\);\n)"
 result,n=re.subn(pat,r'\1\3\2',s)
 assert n==1
 return result

if sys.argv[1]=='unit':
 original=Path('src/providers/transformersAvailability.ts')
 data=original.read_text()
 def check(label,ok):
  res=subprocess.run(['node_modules/.bin/vitest','run','test/providers/transformersAvailability.test.ts'],text=True,capture_output=True)
  print(label,res.stdout,res.stderr,flush=True)
  assert (res.returncode==0)==ok
  if not ok:assert 'local and global' in res.stdout+res.stderr
 check('Unit fixture with normal loading',True)
 original.write_text(move_resolution(data))
 check('Unit fixture with resolver escaping the diagnostic handler',True)
 original.write_text(data.replace('$'+'{optionalPackageInstallHint(installCommand)}','$'+'{installCommand}'))
 check('Unit fixture with only the local install command',False)
 sys.exit()
# Reuse the generated ESM and CJS programs from the actual installed-package acceptance test.
raw=Path('scripts/testPackageArtifact.ts').read_text().split('async function runInstalledTransformersProvider(',1)[1]
backtick=chr(96)
script=raw.split('const script = '+backtick,1)[1].split(backtick+';',1)[0].replace('$'+'{JSON.stringify(modelDir)}','"tiny-bert"').replace('\\\\','\\')
source=[]
for i,suffix in enumerate(['mjs','cjs']):
 wrapper=raw.split('scriptPaths['+str(i)+'],\n    '+backtick,1)[1].split(backtick+',',1)[0]
 suffix='transformers.'+suffix
 program=wrapper.replace('$'+'{script}',script)
 assert diagnostic in program and 'MODULE_NOT_FOUND' in program
 source.append((suffix,program))
def check(label,ok,extra=False):
 for suffix,program in source:
  if extra:
   line='assert.ok(error.message.includes('
   program=program.replace(line,'assert.ok(error.message.includes('+repr(global_hint)+'));\n    '+line)
  (consumer/suffix).write_text(program)
  result=subprocess.run(['node',suffix,'absent'],text=True,capture_output=True,cwd=consumer)
  print(label,suffix,'PASS' if result.returncode==0 else 'FAIL',flush=True)
  if result.returncode:print(result.stderr,flush=True)
  assert (result.returncode==0)==ok
  if not ok:assert diagnostic in result.stderr
check('Existing package test',True)
check('Check both commands for the unresolved SDK',True,True)
files=list((consumer/'node_modules/promptfoo/dist/src').glob('transformersAvailability-*.*js'))
assert files
for f in files:
 print('Move resolution before the diagnostic handler in',f.name)
 f.write_text(move_resolution(f.read_text()))
check('Existing package test after changing the resolver',False)

