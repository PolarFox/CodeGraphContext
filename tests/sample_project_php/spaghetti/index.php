<?php
// Main entrypoint - includes everything
require_once 'config.php';
require 'database.php';
include 'functions.php';

// Top-level execution
$user = getUser($_GET['id']);
if ($user) {
    include 'templates/user_profile.php';
} else {
    include 'templates/error.php';
}
