from pathlib import Path
import subprocess, sys
paths = ['test/esm.test.ts', 'test/evaluatorHelpers.langfuse.test.ts', 'test/integrations/helicone.test.ts', 'test/integrations/langfuse.env.test.ts', 'test/integrations/langfuse.sdk.test.ts', 'test/integrations/langfuse.test.ts', 'test/python/python-preparation-cancellation.test.ts', 'test/python/python-subprocess-cancellation.test.ts', 'test/python/python.integration.test.ts', 'test/python/pythonUtils.test.ts', 'test/python/wrapper.test.ts', 'test/ruby/rubyUtils.test.ts', 'test/ruby/validation.scope.test.ts', 'test/ruby/wrapper.integration.test.ts', 'test/ruby/wrapper.test.ts', 'test/util/azureBlob.test.ts', 'test/util/file.test.ts', 'test/util/fileReference.test.ts', 'test/util/functions/loadFunction.test.ts', 'test/util/interpreterValidation.test.ts', 'test/util/pathUtils.test.ts']
def run(args):
  print('Running',args,flush=True)
  subprocess.run(args,check=True)
run([sys.executable,'-m','unittest','discover','-v','-s','src/python','-p','wrapper_test.py'])
for kind,config in [(False,'vitest.config.ts'), (True,'vitest.integration.config.ts')]:
  tests=[t for t in paths if Path(t).is_file() and t.endswith('.integration.test.ts')==kind]
  if tests:
    run(['node','node_modules/vitest/vitest.mjs','run','--config',config,'--maxWorkers=2','--reporter=verbose','--sequence.shuffle','--sequence.seed=51749',*tests])
