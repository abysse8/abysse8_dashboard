import json
import yaml
import os

def load_contract():
    contract_path = os.path.join(os.path.dirname(__file__), '../contracts/mqtt_topics.yaml')
    with open(contract_path, 'r') as f:
        return yaml.safe_load(f)

def get_topic(name, **kwargs):
    contract = load_contract()
    topic_template = contract['topics'].get(name)
    if not topic_template:
        raise ValueError(f"Topic {name} not found in contract")
    return topic_template.format(**kwargs)

def publish_contract(client, name, payload, **kwargs):
    topic = get_topic(name, **kwargs)
    client.publish(topic, json.dumps(payload))
    print(f"Published to {topic}: {payload}")
