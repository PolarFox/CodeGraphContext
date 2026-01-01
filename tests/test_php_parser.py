"""
Test script for the PHP parser - specifically testing global vs local variable tracking.
"""
import pytest
from pathlib import Path


class MockGenericParser:
    """Mock generic parser for testing."""
    def __init__(self):
        from tree_sitter_languages import get_language, get_parser
        self.language = get_language('php')
        self.parser = get_parser('php')


@pytest.fixture
def php_parser():
    """Create a PHP parser instance."""
    from codegraphcontext.tools.languages.php import PhpTreeSitterParser
    generic_wrapper = MockGenericParser()
    return PhpTreeSitterParser(generic_wrapper)


def test_global_variable_reads_tracked(php_parser, tmp_path):
    """Test that global variable reads ARE tracked."""
    test_file = tmp_path / "test_globals.php"
    test_file.write_text("""<?php
// Global variable defined at top level
$globalVar = "global value";

function useGlobal() {
    global $globalVar;  // Declares intent to use global
    echo $globalVar;    // This read SHOULD be tracked
}

// Top-level usage
echo $globalVar;  // This read SHOULD be tracked
""")

    result = php_parser.parse(test_file)

    # Check that variable_reads contains reads of $globalVar
    variable_reads = result.get('variable_reads', [])
    global_var_reads = [vr for vr in variable_reads if vr['name'] == '$globalVar']

    # Should have at least 2 reads: one in useGlobal(), one at top-level
    assert len(global_var_reads) >= 2, f"Expected at least 2 reads of $globalVar, got {len(global_var_reads)}"

    # Check that we have reads from different contexts
    contexts = {vr['context'] for vr in global_var_reads}
    assert 'useGlobal' in contexts, "Should have read from useGlobal function"
    assert None in contexts, "Should have read from top-level"


def test_local_variable_reads_not_tracked(php_parser, tmp_path):
    """Test that local variable reads are NOT tracked."""
    test_file = tmp_path / "test_locals.php"
    test_file.write_text("""<?php
function mathOperation() {
    $localVar = 10;      // Local variable
    $anotherLocal = 20;  // Another local variable
    $result = $localVar + $anotherLocal;  // Using local variables
    return $result;
}

function processData($input) {
    $temp = $input * 2;  // Local variable
    $output = $temp + 5; // Using local variable
    return $output;
}
""")

    result = php_parser.parse(test_file)

    # Check that variable_reads does NOT contain any local variables
    variable_reads = result.get('variable_reads', [])

    # Should be empty - no global variables in this file
    assert len(variable_reads) == 0, f"Expected 0 variable reads, got {len(variable_reads)}: {variable_reads}"


def test_mixed_global_and_local_variables(php_parser, tmp_path):
    """Test file with both global and local variables - only globals tracked."""
    test_file = tmp_path / "test_mixed.php"
    test_file.write_text("""<?php
// Global variables
$dbHost = "localhost";
$dbName = "testdb";

function connectDatabase() {
    global $dbHost, $dbName;  // Using globals

    // Local variables
    $connection = null;
    $retries = 3;
    $success = false;

    // Using globals (SHOULD be tracked)
    $dsn = "mysql:host=" . $dbHost . ";dbname=" . $dbName;

    // Using locals (should NOT be tracked)
    for ($i = 0; $i < $retries; $i++) {
        $connection = createConnection($dsn);
        if ($connection) {
            $success = true;
            break;
        }
    }

    return $connection;
}

function helperFunction($param) {
    // Pure local variables
    $temp = $param * 2;
    $result = $temp + 10;
    return $result;
}
""")

    result = php_parser.parse(test_file)

    # Check variable_reads
    variable_reads = result.get('variable_reads', [])

    # Should only have reads of global variables ($dbHost, $dbName)
    read_var_names = {vr['name'] for vr in variable_reads}

    # Should contain global variables
    assert '$dbHost' in read_var_names, "Should track reads of $dbHost"
    assert '$dbName' in read_var_names, "Should track reads of $dbName"

    # Should NOT contain local variables
    local_vars = {'$connection', '$retries', '$success', '$dsn', '$i', '$temp', '$result', '$param'}
    for local_var in local_vars:
        assert local_var not in read_var_names, f"Should NOT track local variable {local_var}"


def test_global_keyword_creates_tracking(php_parser, tmp_path):
    """Test that 'global' keyword makes a variable tracked even if not defined at top-level."""
    test_file = tmp_path / "test_global_keyword.php"
    test_file.write_text("""<?php
// No top-level definition of $config

function loadConfig() {
    global $config;  // Declares $config as global
    $config = loadFromFile('config.ini');
}

function getConfigValue($key) {
    global $config;  // Declares intent to use global
    return $config[$key];  // This read SHOULD be tracked
}
""")

    result = php_parser.parse(test_file)

    # Check that $config reads are tracked
    variable_reads = result.get('variable_reads', [])
    config_reads = [vr for vr in variable_reads if vr['name'] == '$config']

    # Should have at least one read in getConfigValue
    assert len(config_reads) >= 1, f"Expected at least 1 read of $config, got {len(config_reads)}"

    # Verify it's in the right context
    contexts = [vr['context'] for vr in config_reads]
    assert 'getConfigValue' in contexts, "Should track $config read in getConfigValue"


def test_superglobals_not_in_variable_reads(php_parser, tmp_path):
    """Test that superglobals are handled separately, not in variable_reads."""
    test_file = tmp_path / "test_superglobals.php"
    test_file.write_text("""<?php
// Using superglobals
$name = $_GET['name'];
$age = $_POST['age'];
$sessionId = $_SESSION['id'];

function processRequest() {
    global $customGlobal;

    // Using superglobals
    $id = $_GET['id'];
    $token = $_SERVER['HTTP_TOKEN'];

    // Using custom global
    return $customGlobal . $id;
}
""")

    result = php_parser.parse(test_file)

    # Superglobals should NOT be in variable_reads
    variable_reads = result.get('variable_reads', [])
    read_var_names = {vr['name'] for vr in variable_reads}

    # Should NOT contain superglobals
    superglobals = {'$_GET', '$_POST', '$_SESSION', '$_SERVER', '$_COOKIE', '$_FILES', '$_REQUEST', '$_ENV', '$GLOBALS'}
    for superglobal in superglobals:
        assert superglobal not in read_var_names, f"Superglobal {superglobal} should not be in variable_reads"

    # But should contain custom global
    assert '$customGlobal' in read_var_names, "Should track custom global variable"


def test_import_types_separated(php_parser, tmp_path):
    """Test that different import types are correctly identified."""
    test_file = tmp_path / "test_imports.php"
    test_file.write_text("""<?php
require_once 'config.php';
require 'database.php';
include 'functions.php';
include_once 'helpers.php';
use MyNamespace\\MyClass;
""")

    result = php_parser.parse(test_file)

    # Check imports
    imports = result.get('imports', [])

    # Create mapping of filename to import_type
    import_types = {imp['name']: imp.get('import_type') for imp in imports}

    assert import_types.get('config.php') == 'require_once', "config.php should be require_once"
    assert import_types.get('database.php') == 'require', "database.php should be require"
    assert import_types.get('functions.php') == 'include', "functions.php should be include"
    assert import_types.get('helpers.php') == 'include_once', "helpers.php should be include_once"
    assert import_types.get('MyNamespace\\MyClass') == 'use', "MyClass should be use"


def test_entrypoint_detection(php_parser, tmp_path):
    """Test that entrypoint detection works correctly."""
    # File with top-level execution code - IS an entrypoint
    entrypoint_file = tmp_path / "entrypoint.php"
    entrypoint_file.write_text("""<?php
require_once 'config.php';

$user = getUser($_GET['id']);
if ($user) {
    echo "Welcome " . $user->name;
} else {
    echo "User not found";
}
""")

    result_entrypoint = php_parser.parse(entrypoint_file)
    assert result_entrypoint.get('is_entrypoint') == True, "File with top-level execution should be an entrypoint"

    # File with only definitions - NOT an entrypoint
    library_file = tmp_path / "library.php"
    library_file.write_text("""<?php
function getUser($id) {
    return fetchFromDatabase($id);
}

function saveUser($user) {
    return saveToDatabase($user);
}

class UserManager {
    public function find($id) {
        return getUser($id);
    }
}
""")

    result_library = php_parser.parse(library_file)
    assert result_library.get('is_entrypoint') == False, "File with only definitions should not be an entrypoint"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
