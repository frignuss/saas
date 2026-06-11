import json
try:
    with open("gemini_result.txt", "r") as f:
        lines = f.readlines()
        # Find the line that starts with 'Response:' and take the rest
        content = "".join(lines)
        if "Response:" in content:
            json_part = content.split("Response:")[1].strip()
            data = json.loads(json_part)
            print("Keys in response:", data.keys())
            if "choices" in data:
                print("Content of first choice:", type(data["choices"][0]["message"]["content"]))
                msg_content = data["choices"][0]["message"]["content"]
                if isinstance(msg_content, list):
                    for i, part in enumerate(msg_content):
                        print(f"Part {i} keys:", part.keys() if isinstance(part, dict) else type(part))
                else:
                    print("Content preview:", str(msg_content)[:200])
except Exception as e:
    print(f"Error parsing: {e}")
