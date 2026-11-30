#!/bin/bash
set -u
PARENT=0773837e15bb632afffb6848a58c59a791008fa1
TREE=b2891298b75e864c23de86c20b74ea440f690744
export GIT_NO_REPLACE_OBJECTS=1 GIT_TERMINAL_PROMPT=0
export GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/testbed GIT_CONFIG_KEY_1=safe.directory GIT_CONFIG_VALUE_1=/parent
stop() { echo "V13_INFRA_ERROR:$1"; exit 97; }
cd /testbed || stop TESTBED_MISSING
before=$(git rev-parse HEAD) || stop GIT_HEAD_UNREADABLE
beforetree=$(git rev-parse 'HEAD^{tree}') || stop GIT_TREE_UNREADABLE
printf 'V13_INITIAL_HEAD=%s\nV13_INITIAL_TREE=%s\n' "$before" "$beforetree"
if ! git cat-file -e "$PARENT^{commit}" 2>/dev/null; then
  echo V13_LOCAL_PARENT_IMPORT_REQUIRED
  test "$(git -C /parent rev-parse HEAD)" = "$PARENT" || stop PARENT_MOUNT_HEAD
  test "$(git -C /parent rev-parse 'HEAD^{tree}')" = "$TREE" || stop PARENT_MOUNT_TREE
  git -c protocol.file.allow=always fetch --no-tags --no-recurse-submodules --update-shallow /parent "$PARENT" || stop LOCAL_PARENT_IMPORT_FAILED
fi
test "$(git rev-parse "$PARENT^{tree}")" = "$TREE" || stop EXPECTED_PARENT_TREE_MISMATCH
tracked=$(git status --porcelain --untracked-files=no) || stop GIT_STATUS_FAILED
if [ "$before" != "$PARENT" ] || [ "$beforetree" != "$TREE" ] || [ -n "$tracked" ]; then
  echo V13_EPHEMERAL_PARENT_RESET
  git reset --hard "$PARENT" || stop RESET_FAILED
fi
test "$(git rev-parse HEAD)" = "$PARENT" || stop HEAD_MISMATCH
test "$(git rev-parse 'HEAD^{tree}')" = "$TREE" || stop TREE_MISMATCH
test -z "$(git status --porcelain --untracked-files=no)" || stop TRACKED_TREE_DIRTY
echo V13_PARENT_VERIFIED
if [ -s /tmp/patch.diff ]; then
  git apply --check /tmp/patch.diff || stop PATCH_CHECK_FAILED
  git apply -v /tmp/patch.diff || stop PATCH_APPLY_FAILED
fi
echo V13_PATCH_STAGE_COMPLETE
echo V13_EVAL_SCRIPT_STARTED
timeout 1800 bash /eval/eval.sh
rc=$?
echo "V13_EVAL_SCRIPT_EXIT=$rc"
if [ "$rc" -eq 124 ]; then echo '>>>>> Tests Timed Out'; exit 98; fi
if [ "$rc" -ne 0 ]; then echo '>>>>> Tests Errored'; exit 99; fi
echo V13_EVAL_SCRIPT_COMPLETE
