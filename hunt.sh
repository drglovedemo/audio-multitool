# Throwaway: the tests among which the crash was, three beside each other, again and again until one crashes.
FILES="tests/test_access_walk.py tests/test_applog.py tests/test_consistency.py tests/test_damaged_programs.py tests/test_display_font.py tests/test_drop_downs.py tests/test_encode_limits.py tests/test_handoffs.py tests/test_intake.py tests/test_job_memory.py tests/test_latestyle.py tests/test_links.py tests/test_mac_build.py tests/test_moving.py tests/test_nav_arrow.py tests/test_no_alert_sounds.py tests/test_older_settings.py tests/test_original_stays.py tests/test_page_change.py tests/test_platform.py tests/test_polish.py tests/test_program_repair.py tests/test_reliability.py tests/test_rowshift.py tests/test_safety_failures.py tests/test_settings_busy.py tests/test_settings_recovery.py tests/test_setup_options.py tests/test_skins.py tests/test_soundbytes.py tests/test_startlog.py tests/test_tags.py tests/test_tidynames.py"
LATE="tools/player/tests/test_output.py tools/analyzer/tests/test_live.py"      # only collected: they load scipy first, as in the run that crashed
end=$((SECONDS + 720))
round=0
while [ $SECONDS -lt $end ]; do
  round=$((round + 1))
  pids=()
  for n in 1 2 3; do
    if [ $n = 1 ]; then export GC_EVERY=40 GC_THREAD=; elif [ $n = 2 ]; then export GC_EVERY=300 GC_THREAD=1; else export GC_EVERY=2000 GC_THREAD=1; fi
    PYTHONPATH=. PYTHONFAULTHANDLER=1 python -X faulthandler -m pytest -v -rfE -p gcstress $FILES $LATE --deselect tools/player/tests --deselect tools/analyzer/tests > out-$n.txt 2>&1 &
    pids+=($!)
  done
  bad=0
  for n in 1 2 3; do
    wait ${pids[$((n - 1))]}; code=$?
    echo "round $round part $n: code $code  $(tail -n 1 out-$n.txt | cut -c1-120)"
    if [ $code -gt 1 ]; then bad=$n; fi
    if [ $code = 1 ]; then grep -E "^FAILED" out-$n.txt | cut -c1-160; fi
  done
  if [ $bad -gt 0 ]; then
    echo "CRASH"; grep -n "Fatal Python error" out-$bad.txt
    at=$(grep -n "Fatal Python error" out-$bad.txt | head -1 | cut -d: -f1)
    sed -n "$((at > 12 ? at - 12 : 1)),$((at + 140))p" out-$bad.txt | cut -c1-240
    exit 1
  fi
done
