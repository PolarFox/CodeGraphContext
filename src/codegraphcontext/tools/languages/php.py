from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from codegraphcontext.utils.debug_log import debug_log, info_logger, error_logger, warning_logger, debug_logger

PHP_QUERIES = {
    "functions": """
        (function_definition
            name: (name) @name
        ) @function_node

        (method_declaration
            name: (name) @name
        ) @function_node

        (anonymous_function_creation_expression) @function_node
    """,
    "classes": """
        (class_declaration
            name: (name) @name
        ) @class
    """,
    "interfaces": """
        (interface_declaration
            name: (name) @name
        ) @interface
    """,
    "traits": """
        (trait_declaration
            name: (name) @name
        ) @trait
    """,
    "imports": """
        (namespace_use_declaration
            (namespace_use_clause
                (qualified_name) @path
            )
        ) @import

        (require_expression
            (_) @path
        ) @import

        (require_once_expression
            (_) @path
        ) @import

        (include_expression
            (_) @path
        ) @import

        (include_once_expression
            (_) @path
        ) @import
    """,
    "calls": """
        (function_call_expression
            function: (name) @name
        )

        (member_call_expression
            name: (name) @name
        )

        (scoped_call_expression
            name: (name) @name
        )
    """,
    "variables": """
        (assignment_expression
            left: (variable_name) @name
            right: (_) @value
        )
    """,
    "superglobals": """
        (variable_name
            (name) @name
        ) @superglobal
    """,
    "global_declarations": """
        (global_declaration
            (variable_name) @name
        ) @global_decl
    """,
    "variable_variables": """
        (dynamic_variable_name
            (variable_name) @name
        ) @dynamic_var
    """,
    "comments": """
        (comment) @comment
    """,
    "trait_uses": """
        (use_declaration
            (name) @trait_name
        ) @use_decl
    """,
}


class PhpTreeSitterParser:
    """A PHP-specific parser using tree-sitter."""

    def __init__(self, generic_parser_wrapper: Any):
        self.generic_parser_wrapper = generic_parser_wrapper
        self.language_name = "php"
        self.language = generic_parser_wrapper.language
        self.parser = generic_parser_wrapper.parser

        self.queries = {
            name: self.language.query(query_str)
            for name, query_str in PHP_QUERIES.items()
        }

        # PHP superglobals list
        self.superglobals = {
            '_GET', '_POST', '_SESSION', '_COOKIE', '_FILES',
            '_SERVER', '_REQUEST', '_ENV', 'GLOBALS'
        }

    def _get_node_text(self, node: Any) -> str:
        """Extract text from a tree-sitter node."""
        return node.text.decode("utf-8")

    def _get_parent_context(self, node: Any, types: Tuple[str, ...] = ('class_declaration', 'trait_declaration', 'interface_declaration', 'function_definition', 'method_declaration')):
        """Find parent context for PHP constructs."""
        curr = node.parent
        while curr:
            if curr.type in types:
                name_node = curr.child_by_field_name('name')
                if name_node:
                    return self._get_node_text(name_node), curr.type, curr.start_point[0] + 1
            curr = curr.parent
        return None, None, None

    def _calculate_complexity(self, node: Any) -> int:
        """Calculate cyclomatic complexity for PHP constructs."""
        complexity_nodes = {
            "if_statement", "elseif_clause", "else_clause", "switch_statement",
            "case_statement", "while_statement", "do_statement", "for_statement",
            "foreach_statement", "catch_clause", "?", "&&", "||", "and", "or"
        }
        count = 1

        def traverse(n):
            nonlocal count
            if n.type in complexity_nodes:
                count += 1
            for child in n.children:
                traverse(child)

        traverse(node)
        return count

    def _get_docstring(self, node: Any) -> Optional[str]:
        """Extract PHPDoc comments as docstrings."""
        # Look for comments before the node
        prev_sibling = node.prev_sibling
        while prev_sibling and prev_sibling.type in ('comment', '\n', ' '):
            if prev_sibling.type == 'comment':
                comment_text = self._get_node_text(prev_sibling)
                # PHP doc comments start with /** or //
                if comment_text.startswith('/**') or comment_text.startswith('//'):
                    return comment_text.strip()
            prev_sibling = prev_sibling.prev_sibling
        return None

    def parse(self, file_path: Path, is_dependency: bool = False) -> Dict[str, Any]:
        """Parses a PHP file and returns its structure."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            source_code = f.read()

        tree = self.parser.parse(bytes(source_code, "utf8"))
        root_node = tree.root_node

        functions = self._find_functions(root_node)
        classes = self._find_classes(root_node)
        interfaces = self._find_interfaces(root_node)
        traits = self._find_traits(root_node)
        imports = self._find_imports(root_node)
        function_calls = self._find_calls(root_node)
        variables = self._find_variables(root_node)
        superglobals = self._find_superglobals(root_node)
        global_declarations = self._find_global_declarations(root_node)
        variable_variables = self._find_variable_variables(root_node)
        trait_uses = self._find_trait_uses(root_node)

        return {
            "file_path": str(file_path),
            "functions": functions,
            "classes": classes,
            "interfaces": interfaces,
            "traits": traits,
            "variables": variables + superglobals + global_declarations + variable_variables,
            "imports": imports,
            "function_calls": function_calls,
            "is_dependency": is_dependency,
            "lang": self.language_name,
            "trait_uses": trait_uses,
        }

    def _find_functions(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all function definitions and methods."""
        # TODO: Implement
        return []

    def _find_classes(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all class declarations."""
        # TODO: Implement
        return []

    def _find_interfaces(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all interface declarations."""
        # TODO: Implement
        return []

    def _find_traits(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all trait declarations."""
        # TODO: Implement
        return []

    def _find_imports(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all use/require/include statements."""
        # TODO: Implement
        return []

    def _find_calls(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all function and method calls."""
        # TODO: Implement
        return []

    def _find_variables(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all variable assignments."""
        # TODO: Implement
        return []

    def _find_superglobals(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all superglobal access ($_GET, $_POST, etc.)."""
        # TODO: Implement
        return []

    def _find_global_declarations(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all 'global $var' declarations."""
        # TODO: Implement
        return []

    def _find_variable_variables(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all variable variable patterns ($$var)."""
        # TODO: Implement
        return []

    def _find_trait_uses(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all 'use TraitName' declarations inside classes."""
        # TODO: Implement
        return []


def pre_scan_php(files: list[Path], parser_wrapper) -> dict:
    """Scans PHP files to create a map of class/function names to their file paths."""
    imports_map = {}
    query_str = """
        (class_declaration
            name: (name) @name
        )
        (interface_declaration
            name: (name) @name
        )
        (trait_declaration
            name: (name) @name
        )
        (function_definition
            name: (name) @name
        )
    """
    query = parser_wrapper.language.query(query_str)

    for file_path in files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                tree = parser_wrapper.parser.parse(bytes(f.read(), "utf8"))

            for capture, _ in query.captures(tree.root_node):
                name = capture.text.decode('utf-8')
                if name not in imports_map:
                    imports_map[name] = []
                imports_map[name].append(str(file_path.resolve()))
        except Exception as e:
            warning_logger(f"Tree-sitter pre-scan failed for {file_path}: {e}")

    return imports_map
