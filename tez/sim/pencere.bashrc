# shellcheck shell=bash
# The shell of a tab of sim-baslat's window (pencere.sh), in KOMUT and after a tab's program has ended. It starts as
# the shell of any terminal does, with ~/.bashrc, and keeps the tab's title: Ubuntu's ~/.bashrc writes its own title
# ("user@computer: folder") at every prompt, so the tab's is written after it, at the end of the prompt.
if [ -f ~/.bashrc ]; then
    # shellcheck source=/dev/null
    . ~/.bashrc
fi
PS1="${PS1}\[\e]0;${SIM_SEKME_BASLIGI}\a\]"
unset SIM_SEKME_BASLIGI
