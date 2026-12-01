#!/bin/bash
# Preserve child exit. cgroup-v2 resource counters, if exposed.
"$@"
rc=$?
mem=NA; cpu=NA
if [ -r /sys/fs/cgroup/memory.peak ]; then read -r mem < /sys/fs/cgroup/memory.peak; fi
if [ -r /sys/fs/cgroup/cpu.stat ]; then cpu=$(awk '$1=="usage_usec" {print $2; exit}' /sys/fs/cgroup/cpu.stat); fi
printf '\nV41_CGROUP %s %s\n' "$mem" "${cpu:-NA}"
exit "$rc"
