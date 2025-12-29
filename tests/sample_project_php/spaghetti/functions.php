<?php
// Mixed functions and top-level code
include_once 'database.php';

function getUser($id) {
    global $pdo;  // Uses global from database.php
    $stmt = $pdo->prepare("SELECT * FROM users WHERE id = ?");
    $stmt->execute([$id]);
    return $stmt->fetch();
}

// Top-level - executes immediately when included
echo "Functions loaded\n";
$loadedAt = time();
