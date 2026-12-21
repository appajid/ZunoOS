# usage: cmd.sh ARCH 'python code'  — waits for the result
a=$1; b=${ZUNO_LAB:?}/box-$a; n=0; while [ -e $b/cmd-$n.py ]; do n=$((n+1)); done; printf '%s\n' "$2" > $b/.t; mv $b/.t $b/cmd-$n.py
for i in $(seq 1800); do [ -e $b/out-$n.txt ] && { cat $b/out-$n.txt; exit; }; sleep 1; done; echo TIMEOUT
