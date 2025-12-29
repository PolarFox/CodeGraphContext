<?php
// Configuration - conditionally includes
$env = getenv('APP_ENV') ?: 'development';

if ($env === 'production') {
    require_once 'config/production.php';
} else {
    require_once 'config/development.php';
}

include_once 'helpers.php';
