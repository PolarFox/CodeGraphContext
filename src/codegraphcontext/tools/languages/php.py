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
        ) @use_import

        (require_expression
            (_) @path
        ) @require_import

        (require_once_expression
            (_) @path
        ) @require_once_import

        (include_expression
            (_) @path
        ) @include_import

        (include_once_expression
            (_) @path
        ) @include_once_import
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
    "variable_reads": """
        (variable_name
            (name) @name
        ) @var_read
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
    "top_level_statements": """
        (program (expression_statement) @stmt)
        (program (echo_statement) @stmt)
        (program (try_statement) @stmt)
        (program (foreach_statement) @stmt)
        (program (for_statement) @stmt)
        (program (while_statement) @stmt)
        (program (if_statement) @stmt)
        (program (do_statement) @stmt)
        (program (switch_statement) @stmt)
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
        variable_reads = self._find_variable_reads(root_node)
        top_level_statements = self._find_top_level_statements(root_node)
        entrypoint_info = self._find_entrypoint_info(root_node)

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
            "variable_reads": variable_reads,
            "top_level_statements": top_level_statements,
            "is_entrypoint": entrypoint_info["is_entrypoint"],
        }

    def _find_functions(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all function definitions and methods."""
        functions = []
        query = self.queries["functions"]
        all_captures = list(query.captures(root_node))

        captures_by_function = {}
        for node, capture_name in all_captures:
            if capture_name == 'function_node':
                captures_by_function[id(node)] = {'node': node, 'name': None}

        for node, capture_name in all_captures:
            if capture_name == 'name':
                for func_id, func_data in captures_by_function.items():
                    func_node = func_data['node']
                    if (node.start_byte >= func_node.start_byte and
                        node.end_byte <= func_node.end_byte):
                        captures_by_function[func_id]['name'] = self._get_node_text(node)
                        break

        for func_data in captures_by_function.values():
            func_node = func_data['node']
            name = func_data['name'] or '<anonymous>'

            # Parse parameters
            args = []
            for child in func_node.children:
                if child.type == 'formal_parameters':
                    for param_child in child.children:
                        if param_child.type == 'simple_parameter' or param_child.type == 'variadic_parameter':
                            for var_node in param_child.children:
                                if var_node.type == 'variable_name':
                                    args.append(self._get_node_text(var_node))

            context, context_type, _ = self._get_parent_context(func_node)
            class_context = context if context_type in ('class_declaration', 'trait_declaration') else None
            docstring = self._get_docstring(func_node)

            functions.append({
                "name": name,
                "line_number": func_node.start_point[0] + 1,
                "end_line": func_node.end_point[0] + 1,
                "args": args,
                "source": self._get_node_text(func_node),
                "source_code": self._get_node_text(func_node),
                "docstring": docstring,
                "cyclomatic_complexity": self._calculate_complexity(func_node),
                "context": context,
                "context_type": context_type,
                "class_context": class_context,
                "decorators": [],
                "lang": self.language_name,
                "is_dependency": False,
            })

        return functions

    def _find_classes(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all class declarations."""
        classes = []
        query = self.queries["classes"]
        all_captures = list(query.captures(root_node))

        captures_by_class = {}
        for node, capture_name in all_captures:
            if capture_name == 'class':
                captures_by_class[id(node)] = {'node': node, 'name': None}

        for node, capture_name in all_captures:
            if capture_name == 'name':
                for class_id, class_data in captures_by_class.items():
                    class_node = class_data['node']
                    if (node.start_byte >= class_node.start_byte and
                        node.end_byte <= class_node.end_byte):
                        captures_by_class[class_id]['name'] = self._get_node_text(node)
                        break

        for class_data in captures_by_class.values():
            class_node = class_data['node']
            name = class_data['name']

            if name:
                bases = []
                for child in class_node.children:
                    if child.type == 'base_clause':
                        for subchild in child.children:
                            if subchild.type == 'name' or subchild.type == 'qualified_name':
                                bases.append(self._get_node_text(subchild))
                    elif child.type == 'class_interface_clause':
                        for subchild in child.children:
                            if subchild.type == 'name' or subchild.type == 'qualified_name':
                                bases.append(self._get_node_text(subchild))

                docstring = self._get_docstring(class_node)

                classes.append({
                    "name": name,
                    "line_number": class_node.start_point[0] + 1,
                    "end_line": class_node.end_point[0] + 1,
                    "bases": bases,
                    "source": self._get_node_text(class_node),
                    "source_code": self._get_node_text(class_node),
                    "docstring": docstring,
                    "context": None,
                    "decorators": [],
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return classes

    def _find_interfaces(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all interface declarations."""
        interfaces = []
        query = self.queries["interfaces"]
        all_captures = list(query.captures(root_node))

        captures_by_interface = {}
        for node, capture_name in all_captures:
            if capture_name == 'interface':
                captures_by_interface[id(node)] = {'node': node, 'name': None}

        for node, capture_name in all_captures:
            if capture_name == 'name':
                for iface_id, iface_data in captures_by_interface.items():
                    iface_node = iface_data['node']
                    if (node.start_byte >= iface_node.start_byte and
                        node.end_byte <= iface_node.end_byte):
                        captures_by_interface[iface_id]['name'] = self._get_node_text(node)
                        break

        for iface_data in captures_by_interface.values():
            iface_node = iface_data['node']
            name = iface_data['name']

            if name:
                docstring = self._get_docstring(iface_node)

                interfaces.append({
                    "name": name,
                    "line_number": iface_node.start_point[0] + 1,
                    "end_line": iface_node.end_point[0] + 1,
                    "source": self._get_node_text(iface_node),
                    "source_code": self._get_node_text(iface_node),
                    "docstring": docstring,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return interfaces

    def _find_traits(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all trait declarations."""
        traits = []
        query = self.queries["traits"]
        all_captures = list(query.captures(root_node))

        captures_by_trait = {}
        for node, capture_name in all_captures:
            if capture_name == 'trait':
                captures_by_trait[id(node)] = {'node': node, 'name': None}

        for node, capture_name in all_captures:
            if capture_name == 'name':
                for trait_id, trait_data in captures_by_trait.items():
                    trait_node = trait_data['node']
                    if (node.start_byte >= trait_node.start_byte and
                        node.end_byte <= trait_node.end_byte):
                        captures_by_trait[trait_id]['name'] = self._get_node_text(node)
                        break

        for trait_data in captures_by_trait.values():
            trait_node = trait_data['node']
            name = trait_data['name']

            if name:
                docstring = self._get_docstring(trait_node)

                traits.append({
                    "name": name,
                    "line_number": trait_node.start_point[0] + 1,
                    "end_line": trait_node.end_point[0] + 1,
                    "source": self._get_node_text(trait_node),
                    "source_code": self._get_node_text(trait_node),
                    "docstring": docstring,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return traits

    def _find_imports(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all use/require/include statements."""
        imports = []
        query = self.queries["imports"]
        all_captures = list(query.captures(root_node))

        # Map capture names to import types
        import_type_map = {
            'use_import': 'use',
            'require_import': 'require',
            'require_once_import': 'require_once',
            'include_import': 'include',
            'include_once_import': 'include_once',
        }

        captures_by_import = {}
        for node, capture_name in all_captures:
            if capture_name in import_type_map:
                captures_by_import[id(node)] = {
                    'node': node,
                    'path': None,
                    'import_type': import_type_map[capture_name]
                }

        for node, capture_name in all_captures:
            if capture_name == 'path':
                for import_id, import_data in captures_by_import.items():
                    import_node = import_data['node']
                    if (node.start_byte >= import_node.start_byte and
                        node.end_byte <= import_node.end_byte):
                        captures_by_import[import_id]['path'] = self._get_node_text(node)
                        break

        for import_data in captures_by_import.values():
            import_node = import_data['node']
            path = import_data['path']
            import_type = import_data['import_type']

            if path:
                path = path.strip('\'"')

                imports.append({
                    "name": path,
                    "full_import_name": self._get_node_text(import_node),
                    "line_number": import_node.start_point[0] + 1,
                    "alias": None,
                    "import_type": import_type,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return imports

    def _find_calls(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all function and method calls."""
        calls = []
        query = self.queries["calls"]

        for node, capture_name in query.captures(root_node):
            if capture_name == 'name':
                name = self._get_node_text(node)

                calls.append({
                    "name": name,
                    "full_name": name,
                    "line_number": node.start_point[0] + 1,
                    "args": [],
                    "inferred_obj_type": None,
                    "context": None,
                    "class_context": None,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return calls

    def _find_variables(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all variable assignments."""
        variables = []
        query = self.queries["variables"]

        captures_by_assignment = {}
        for node, capture_name in query.captures(root_node):
            if capture_name == 'name':
                current = node.parent
                while current and current.type != 'assignment_expression':
                    current = current.parent
                if current:
                    assignment_id = id(current)
                    if assignment_id not in captures_by_assignment:
                        captures_by_assignment[assignment_id] = {'node': current, 'name': None, 'value': None}
                    captures_by_assignment[assignment_id]['name'] = self._get_node_text(node)
            elif capture_name == 'value':
                current = node.parent
                while current and current.type != 'assignment_expression':
                    current = current.parent
                if current:
                    assignment_id = id(current)
                    if assignment_id not in captures_by_assignment:
                        captures_by_assignment[assignment_id] = {'node': current, 'name': None, 'value': None}
                    captures_by_assignment[assignment_id]['value'] = self._get_node_text(node)

        for var_data in captures_by_assignment.values():
            name = var_data['name']
            value = var_data['value']

            if name:
                variables.append({
                    "name": name,
                    "line_number": var_data['node'].start_point[0] + 1,
                    "value": value,
                    "type": "local",
                    "context": None,
                    "class_context": None,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return variables

    def _find_superglobals(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all superglobal access ($_GET, $_POST, etc.)."""
        superglobals_found = []
        query = self.queries["superglobals"]

        seen = set()
        for node, capture_name in query.captures(root_node):
            if capture_name == 'name':
                var_name = self._get_node_text(node)
                if var_name in self.superglobals:
                    key = (var_name, node.start_point[0] + 1)
                    if key not in seen:
                        seen.add(key)
                        superglobals_found.append({
                            "name": f"${var_name}",
                            "line_number": node.start_point[0] + 1,
                            "value": None,
                            "type": "superglobal",
                            "superglobal_name": var_name,
                            "context": None,
                            "class_context": None,
                            "lang": self.language_name,
                            "is_dependency": False,
                        })

        return superglobals_found

    def _find_global_declarations(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all 'global $var' declarations."""
        globals_found = []
        query = self.queries["global_declarations"]

        for node, capture_name in query.captures(root_node):
            if capture_name == 'name':
                name = self._get_node_text(node)

                globals_found.append({
                    "name": name,
                    "line_number": node.start_point[0] + 1,
                    "value": None,
                    "type": "global",
                    "context": None,
                    "class_context": None,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return globals_found

    def _find_variable_variables(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all variable variable patterns ($$var)."""
        dynamic_vars = []
        query = self.queries["variable_variables"]

        for node, capture_name in query.captures(root_node):
            if capture_name == 'name':
                name = self._get_node_text(node)

                dynamic_vars.append({
                    "name": f"$${name}",
                    "line_number": node.start_point[0] + 1,
                    "value": None,
                    "type": "dynamic",
                    "is_dynamic": True,
                    "context": None,
                    "class_context": None,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return dynamic_vars

    def _find_variable_reads(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find reads of GLOBAL variables only (not local variables)."""
        variable_reads = []

        # First, collect all global variable names (without $ prefix for comparison)
        global_var_names = set()

        # 1. Variables declared with 'global' keyword
        global_decl_query = self.queries["global_declarations"]
        for node, capture_name in global_decl_query.captures(root_node):
            if capture_name == 'name':
                var_name = self._get_node_text(node)
                # Remove $ prefix if present for consistent comparison
                var_name = var_name.lstrip('$')
                global_var_names.add(var_name)

        # 2. Top-level variable assignments (variables defined at file scope)
        var_query = self.queries["variables"]
        for node, capture_name in var_query.captures(root_node):
            if capture_name == 'name':
                # Check if this is at the top level (no function/class context)
                context, _, _ = self._get_parent_context(node)
                if context is None:
                    var_name = self._get_node_text(node)
                    # Remove $ prefix if present for consistent comparison
                    var_name = var_name.lstrip('$')
                    global_var_names.add(var_name)

        # Now find reads of only these global variables
        query = self.queries["variable_reads"]
        seen = set()

        for node, capture_name in query.captures(root_node):
            if capture_name == 'name':
                var_name = self._get_node_text(node)

                # ONLY track reads of global variables
                if var_name not in global_var_names:
                    continue

                # Skip superglobals - they're handled separately
                if var_name in self.superglobals:
                    continue

                # Find the variable_name node (parent of name node)
                var_node = node.parent
                if not var_node or var_node.type != 'variable_name':
                    continue

                # Check if this is a write (left side of assignment)
                parent = var_node.parent
                is_write = False
                if parent and parent.type == 'assignment_expression':
                    # Check if this variable is on the left side
                    left_child = parent.child_by_field_name('left')
                    if left_child and var_node.start_byte >= left_child.start_byte and var_node.end_byte <= left_child.end_byte:
                        is_write = True

                # Skip if it's a write or global declaration
                if is_write:
                    continue

                # Check if it's in a global declaration (also skip)
                curr = var_node.parent
                while curr:
                    if curr.type == 'global_declaration':
                        is_write = True
                        break
                    curr = curr.parent

                if is_write:
                    continue

                # Deduplicate by location
                key = (var_name, var_node.start_point[0] + 1, var_node.start_point[1])
                if key in seen:
                    continue
                seen.add(key)

                # Get context
                context, context_type, _ = self._get_parent_context(var_node)
                class_context = context if context_type in ('class_declaration', 'trait_declaration') else None

                variable_reads.append({
                    "name": f"${var_name}",
                    "line_number": var_node.start_point[0] + 1,
                    "type": "read",
                    "context": context,
                    "context_type": context_type,
                    "class_context": class_context,
                    "lang": self.language_name,
                    "is_dependency": False,
                })

        return variable_reads

    def _find_top_level_statements(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all top-level executable statements."""
        statements = []
        query = self.queries["top_level_statements"]

        for node, capture_name in query.captures(root_node):
            if capture_name == 'stmt':
                statements.append({
                    "type": node.type,
                    "line_number": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "source": self._get_node_text(node),
                    "lang": self.language_name,
                })

        return statements

    def _find_entrypoint_info(self, root_node: Any) -> Dict[str, Any]:
        """Detect if file is an entrypoint (has executable top-level code)."""
        top_level_statements = self._find_top_level_statements(root_node)

        # Count meaningful statements (exclude simple assignments and function definitions)
        meaningful_count = 0
        for stmt in top_level_statements:
            # Expression statements could be function calls, instantiations, etc.
            # Try/catch, loops, conditionals are definitely meaningful
            if stmt['type'] in ('try_statement', 'foreach_statement', 'for_statement',
                               'while_statement', 'if_statement', 'do_statement',
                               'switch_statement', 'echo_statement'):
                meaningful_count += 1
            elif stmt['type'] == 'expression_statement':
                # Check if it's not just a simple assignment
                # This is a heuristic - if source contains function calls or new keyword, count it
                source = stmt['source'].lower()
                if '(' in source or 'new ' in source or '->' in source or '::' in source:
                    meaningful_count += 1

        is_entrypoint = meaningful_count > 0

        return {
            "is_entrypoint": is_entrypoint,
            "top_level_statement_count": len(top_level_statements),
            "meaningful_statement_count": meaningful_count,
        }

    def _find_trait_uses(self, root_node: Any) -> list[Dict[str, Any]]:
        """Find all 'use TraitName' declarations inside classes."""
        trait_uses = []
        query = self.queries["trait_uses"]

        for node, capture_name in query.captures(root_node):
            if capture_name == 'use_decl':
                trait_name = None
                for n, c in query.captures(node):
                    if c == 'trait_name':
                        trait_name = self._get_node_text(n)
                        break

                if trait_name:
                    context, context_type, _ = self._get_parent_context(node, ('class_declaration',))
                    if context:
                        trait_uses.append({
                            "class": context,
                            "trait": trait_name,
                            "line_number": node.start_point[0] + 1,
                            "lang": self.language_name,
                            "is_dependency": False,
                        })

        return trait_uses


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
