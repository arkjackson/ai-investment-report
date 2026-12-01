from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI()

response = client.responses.create(
    model="gpt-6.2-astra",
    input="자산운용 일일 보고서의 목적을 한 문장으로 설명해줘.",
    max_output_tokens=300,
)

print(response.output_text)