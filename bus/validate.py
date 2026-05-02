import json
import os
import jsonschema
import yaml

def load_schema(name):
    schema_path = os.path.join(os.path.dirname(__file__), f'../contracts/{name}.schema.json')
    with open(schema_path, 'r') as f:
        return json.load(f)

def validate_payload(name, payload):
    schema = load_schema(name)
    jsonschema.validate(instance=payload, schema=schema)
