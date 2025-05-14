            import os
            import uuid
            from io import BytesIO
            from flask import Flask, request, send_file
            from PIL import Image, ImageDraw, ImageFont
            from reportlab.pdfgen import canvas
            from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
            from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, CallbackContext, CallbackQueryHandler
            from dotenv import load_dotenv

            load_dotenv()

            # تهيئة Flask لإنشاء الروابط
            app = Flask(__name__)
            TOKEN = os.getenv('TOKEN') or '7731691794:AAH7j_TcnpATCC65KEFF1z7KdRkz0nW23cs'
            PORT = int(os.environ.get('PORT', 5000))
            URL = os.getenv('REPLIT_URL')  # سيتم تعيينه في Replit

            # تخزين مؤقت لبيانات المستخدمين
            user_data = {}

            @app.route('/certificate/<cert_id>/<name>')
            def generate_certificate(cert_id, name):
                if cert_id not in user_data:
                    return "Certificate template not found", 404

                data = user_data[cert_id]
                img = Image.open(BytesIO(data['certificate']))
                draw = ImageDraw.Draw(img)

                try:
                    font = ImageFont.truetype("arial.ttf", data['font_size'])
                except:
                    font = ImageFont.load_default()

                draw.text((data['x_position'], data['y_position']), name, font=font, fill=data['text_color'])

                img_io = BytesIO()
                img.save(img_io, 'PNG')
                img_io.seek(0)

                return send_file(img_io, mimetype='image/png')

            def start(update: Update, context: CallbackContext) -> None:
                update.message.reply_text('مرحباً! أرسل لي صورة الشهادة بدون الأسماء لبدأ العملية.')

            def handle_image(update: Update, context: CallbackContext) -> None:
                user_id = update.message.from_user.id
                photo_file = update.message.photo[-1].get_file()
                photo_bytes = BytesIO()
                photo_file.download(out=photo_bytes)

                user_data[user_id] = {
                    'certificate': photo_bytes.getvalue(),
                    'step': 'x_position'
                }

                update.message.reply_text('تم استلام الشهادة. أين موقع الاسم؟ أرسل الإحداثي الأفقي (X)')

            def handle_text(update: Update, context: CallbackContext) -> None:
                user_id = update.message.from_user.id
                if user_id not in user_data:
                    return

                text = update.message.text
                data = user_data[user_id]

                if data['step'] == 'x_position':
                    try:
                        x = int(text)
                        data['x_position'] = x
                        data['step'] = 'y_position'
                        update.message.reply_text('حسناً، الآن أرسل الإحداثي الرأسي (Y)')
                    except ValueError:
                        update.message.reply_text('الرجاء إدخال رقم صحيح للإحداثي الأفقي')

                elif data['step'] == 'y_position':
                    try:
                        y = int(text)
                        data['y_position'] = y
                        data['step'] = 'font_size'
                        update.message.reply_text('ما حجم الخط الذي تريده؟')
                    except ValueError:
                        update.message.reply_text('الرجاء إدخال رقم صحيح للإحداثي الرأسي')

                elif data['step'] == 'font_size':
                    try:
                        size = int(text)
                        data['font_size'] = size
                        data['step'] = 'text_color'
                        update.message.reply_text('ما لون النص الذي تريده؟ (مثال: black, white, #000000)')
                    except ValueError:
                        update.message.reply_text('الرجاء إدخال رقم صحيح لحجم الخط')

                elif data['step'] == 'text_color':
                    data['text_color'] = text
                    data['step'] = 'preview'

                    # إنشاء معاينة
                    img = Image.open(BytesIO(data['certificate']))
                    draw = ImageDraw.Draw(img)

                    try:
                        font = ImageFont.truetype("arial.ttf", data['font_size'])
                    except:
                        font = ImageFont.load_default()

                    draw.text((data['x_position'], data['y_position']), "معاينة", font=font, fill=data['text_color'])

                    img_io = BytesIO()
                    img.save(img_io, 'PNG')
                    img_io.seek(0)

                    update.message.reply_photo(photo=img_io, caption='هذه هي معاينة الشهادة. هل تريد المتابعة؟',
                                            reply_markup=InlineKeyboardMarkup([
                                                [InlineKeyboardButton("نعم", callback_data="approve"),
                                                InlineKeyboardButton("لا", callback_data="cancel")]
                                            ]))

            def button_handler(update: Update, context: CallbackContext) -> None:
                query = update.callback_query
                user_id = query.from_user.id

                if query.data == "approve":
                    if user_id not in user_data:
                        return

                    keyboard = [
                        [InlineKeyboardButton("دفعة واحدة (PDF)", callback_data="batch_pdf")],
                        [InlineKeyboardButton("روابط فردية", callback_data="individual_links")]
                    ]

                    query.edit_message_caption(caption='كيف تريد إنشاء الشهادات؟',
                                             reply_markup=InlineKeyboardMarkup(keyboard))

                elif query.data == "batch_pdf":
                    query.edit_message_caption(caption='أرسل لي الأسماء في رسالة واحدة، كل اسم في سطر مستقل')
                    user_data[user_id]['step'] = 'batch_names'

                elif query.data == "individual_links":
                    cert_id = str(uuid.uuid4())
                    user_data[cert_id] = user_data[user_id]
                    del user_data[user_id]

                    link = f"{URL}/certificate/{cert_id}/اسمك"
                    query.edit_message_caption(caption=f'يمكنك مشاركة هذا الرابط:\n{link}\n\nسيتم استبدال "اسمك" بالاسم الذي يدخله المستخدم')

            def handle_batch_names(update: Update, context: CallbackContext) -> None:
                user_id = update.message.from_user.id
                if user_id not in user_data or user_data[user_id]['step'] != 'batch_names':
                    return

                names = update.message.text.split('\n')
                data = user_data[user_id]

                # إنشاء PDF
                pdf_io = BytesIO()
                pdf = canvas.Canvas(pdf_io)

                for i, name in enumerate(names):
                    img = Image.open(BytesIO(data['certificate']))
                    draw = ImageDraw.Draw(img)

                    try:
                        font = ImageFont.truetype("arial.ttf", data['font_size'])
                    except:
                        font = ImageFont.load_default()

                    draw.text((data['x_position'], data['y_position']), name.strip(), font=font, fill=data['text_color'])

                    img_io = BytesIO()
                    img.save(img_io, 'PNG')
                    img_io.seek(0)

                    pdf.drawImage(img_io, 0, 0, width=img.width, height=img.height)
                    if i < len(names) - 1:
                        pdf.showPage()

                pdf.save()
                pdf_io.seek(0)

                update.message.reply_document(document=pdf_io, filename='شهادات.pdf')
                del user_data[user_id]

            def main() -> None:
                updater = Updater(TOKEN)
                dispatcher = updater.dispatcher

                dispatcher.add_handler(CommandHandler("start", start))
                dispatcher.add_handler(MessageHandler(Filters.photo, handle_image))
                dispatcher.add_handler(MessageHandler(Filters.text & ~Filters.command, handle_text))
                dispatcher.add_handler(CallbackQueryHandler(button_handler))

                # بدء Flask في خيط منفصل
                from threading import Thread
                Thread(target=app.run, kwargs={'host': '0.0.0.0', 'port': PORT}).start()

                # بدء البوت
                updater.start_polling()
                updater.idle()

            if __name__ == '__main__':
                main()