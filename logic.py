import json
import time
import base64
import requests
import asyncio
from concurrent.futures import ThreadPoolExecutor
from config import *
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

class FusionBrainAPI:
    def __init__(self, url, api_key, secret_key):
        self.URL = url
        self.AUTH_HEADERS = {
            'X-Key': f'Key {api_key}',
            'X-Secret': f'Secret {secret_key}',
        }

    def get_pipeline(self):
        try:
            response = requests.get(self.URL + 'key/api/v1/pipelines', headers=self.AUTH_HEADERS, timeout=10)
            response.raise_for_status()
            data = response.json()
            return data[0]['id']
        except Exception as e:
            raise Exception(f"Ошибка получения pipeline: {e}")

    def generate(self, prompt, pipeline_id, images=1, width=1024, height=1024):
        try:
            params = {
                "type": "GENERATE",
                "numImages": images,
                "width": width,
                "height": height,
                "generateParams": {"query": f"{prompt}"}
            }

            data = {
                'pipeline_id': (None, pipeline_id),
                'params': (None, json.dumps(params), 'application/json')
            }
            response = requests.post(self.URL + 'key/api/v1/pipeline/run', headers=self.AUTH_HEADERS, files=data, timeout=10)
            response.raise_for_status()
            data = response.json()
            return data['uuid']
        except Exception as e:
            raise Exception(f"Ошибка генерации: {e}")

    def check_generation(self, request_id, attempts=20, delay=15):
        for attempt in range(attempts):
            try:
                response = requests.get(self.URL + 'key/api/v1/pipeline/status/' + request_id, headers=self.AUTH_HEADERS, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                if data['status'] == 'DONE':
                    return data['result']['files']
                elif data['status'] == 'FAILED':
                    raise Exception(f"Генерация failed: {data.get('error', 'Unknown error')}")
                
            except Exception as e:
                if attempt == attempts - 1:
                    raise e
            
            time.sleep(delay)
        
        raise Exception("Превышено время ожидания генерации")

async def generate_image_async(prompt):
    def sync_generate():
        api = FusionBrainAPI('https://api-key.fusionbrain.ai/', open_key, secret_key)
        pipeline_id = api.get_pipeline()
        uuid = api.generate(prompt, pipeline_id)
        files = api.check_generation(uuid)
        return files[0] if files else None
    
    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor() as pool:
        return await loop.run_in_executor(pool, sync_generate)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Привет! Отправь мне описание картинки для генерации')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    prompt = update.message.text
    
    if len(prompt) < 3:
        await update.message.reply_text("Запрос слишком короткий. Опишите картинку подробнее.")
        return
    
    progress_message = await update.message.reply_text("🔄 Генерирую картинку... Это займет 1-3 минуты")
    
    try:
        image_data = await generate_image_async(prompt)
        
        if image_data:
            await progress_message.delete()
            await update.message.reply_photo(photo=base64.b64decode(image_data), caption=f"Ваш запрос: '{prompt}'")
        else:
            await progress_message.edit_text("❌ Не удалось сгенерировать изображение")
            
    except Exception as e:
        await progress_message.edit_text(f"❌ Ошибка: {str(e)}")

def main():
    application = Application.builder().token(token).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    application.run_polling()

if __name__ == '__main__':
    main()