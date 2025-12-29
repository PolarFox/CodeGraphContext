<?php
// Uses globals initialized elsewhere - should create entities for unknown globals
global $dbHost, $dbName;  // References globals from config.php

$pdo = new PDO("mysql:host=$dbHost;dbname=$dbName", "root", "");

// Also uses GLOBALS superglobal
if ($GLOBALS['appConfig']['debug']) {
    echo "Debug mode enabled\n";
}
