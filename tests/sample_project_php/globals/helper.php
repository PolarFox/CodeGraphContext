<?php
function getDbHost() {
    global $dbHost;  // Uses global inside function
    return $dbHost;
}

function logMessage($msg) {
    global $logLevel;  // Global that is NEVER initialized anywhere - should still be tracked
    if ($logLevel >= 2) {
        echo $msg;
    }
}
