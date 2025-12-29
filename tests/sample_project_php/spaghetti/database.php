<?php
// Database setup with top-level try/catch
require_once 'config.php';  // Depends on config

try {
    $pdo = new PDO($dsn, $dbUser, $dbPass);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
} catch (PDOException $e) {
    require 'error_handler.php';
    handleDbError($e);
}
