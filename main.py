    import os
    import uuid
    import asyncio
    from io import BytesIO
    from flask import Flask, request, send_file
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from bidi.algorithm import get_display
    from arabic_reshaper import reshape
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import (
        Application,
        CommandHandler,
        MessageHandler,
        filters,
        ContextTypes,
        CallbackQueryHandler
    )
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
            font = ImageFont.truetype(
                "Playpen_Sans_Arabic/PlaypenSansArabic-VariableFont_wght.ttf",
                data['font_size'],
                layout_engine=ImageFont.LAYOUT_RAQM
            )
        except:
            font = ImageFont.load_default()

        reshaped_text = reshape(name)
        bidi_text = get_display(reshaped_text)
        draw.text((data['x_position'], data['y_position']), bidi_text, font=font, fill=data['text_color'])

        img_io = BytesIO()
        img.save(img_io, 'PNG')
        img_io.seek(0)

        return send_file(img_io, mimetype='image/png')

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text('مرحباً! أرسل لي صورة الشهادة بدون الأسماء لبدأ العملية.')

    async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.message.from_user.id
        photo_file = await update.message.photo[-1].get_file()
        photo_bytes = BytesIO()
        await photo_file.download_to_memory(out=photo_bytes)

        img = Image.open(photo_bytes)
        width, height = img.size

        user_data[user_id] = {
            'certificate': photo_bytes.getvalue(),
            'image_width': width,
            'image_height': height,
            'step': 'x_position'
        }

        await update.message.reply_text(f'تم استلام الشهادة (الأبعاد: {width}x{height}).\nأين موقع الاسم؟ أرسل الإحداثي الأفقي (X) بين 0 و 2')

    async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.message.from_user.id
        if user_id not in user_data:
            return

        text = update.message.text
        data = user_data[user_id]

        ALLOWED_COLORS = ['black', 'white', 'gold', 'navy', 'maroon']

        if data['step'] == 'x_position':
            try:
                x = float(text)
                if x < 0 or x > 2:
                    await update.message.reply_text('الرجاء إدخال رقم بين 0 و 2')
                    return
                data['x_position'] = int(data['image_width'] * (x / 2))
                data['step'] = 'y_position'
                await update.message.reply_text('حسناً، الآن أرسل الإحداثي الرأسي (Y) بين 0 و 2')
            except ValueError:
                await update.message.reply_text('الرجاء إدخال رقم صحيح بين 0 و 2')

        elif data['step'] == 'y_position':
            try:
                y = float(text)
                if y < 0 or y > 2:
                    await update.message.reply_text('الرجاء إدخال رقم بين 0 و 2')
                    return
                data['y_position'] = int(data['image_height'] * (y / 2))
                data['step'] = 'font_size'
                await update.message.reply_text('ما حجم الخط الذي تريده؟')
            except ValueError:
                await update.message.reply_text('الرجاء إدخال رقم صحيح بين 0 و 2')

        elif data['step'] == 'font_size':
            try:
                size = int(text)
                data['font_size'] = size
                data['step'] = 'text_color'
                await update.message.reply_text('اختر لون النص (black, white, gold, navy, maroon):')
            except ValueError:
                await update.message.reply_text('الرجاء إدخال رقم صحيح لحجم الخط')

        elif data['step'] == 'text_color':
            color = text.lower()
            if color not in ALLOWED_COLORS:
                await update.message.reply_text('الرجاء اختيار أحد هذه الألوان: black, white, gold, navy, maroon')
                return
            data['text_color'] = color
            data['step'] = 'preview'

            # إنشاء معاينة
            img = Image.open(BytesIO(data['certificate']))
            draw = ImageDraw.Draw(img)

            try:
                font = ImageFont.truetype(
                    "Playpen_Sans_Arabic/PlaypenSansArabic-VariableFont_wght.ttf",
                    data['font_size'],
                    layout_engine=ImageFont.LAYOUT_RAQM
                )
            except:
                font = ImageFont.load_default()

            preview_text = "معاينة"
            reshaped_text = reshape(preview_text)
            bidi_text = get_display(reshaped_text)
            draw.text((data['x_position'], data['y_position']), bidi_text, font=font, fill=data['text_color'])

            img_io = BytesIO()
            img.save(img_io, 'PNG')
            img_io.seek(0)

            await update.message.reply_photo(
                photo=img_io,
                caption='هذه هي معاينة الشهادة. هل تريد المتابعة؟',
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("نعم", callback_data="approve"),
                    [InlineKeyboardButton("لا", callback_data="cancel")]
                ])
            )

    async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        await query.answer()
        user_id = query.from_user.id

        if query.data == "approve":
            if user_id not in user_data:
                return

            keyboard = [
                [InlineKeyboardButton("دفعة واحدة (PDF)", callback_data="batch_pdf")],
                [InlineKeyboardButton("روابط فردية", callback_data="individual_links")]
            ]

            await query.edit_message_caption(
                caption='كيف تريد إنشاء الشهادات؟',
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

        elif query.data == "batch_pdf":
            await query.edit_message_caption(caption='أرسل لي الأسماء في رسالة واحدة، كل اسم في سطر مستقل')
            user_data[user_id]['step'] = 'batch_names'

        elif query.data == "individual_links":
            cert_id = str(uuid.uuid4())
            user_data[cert_id] = user_data[user_id]
            del user_data[user_id]

            link = f"{URL}/certificate/{cert_id}/اسمك"
            await query.edit_message_caption(
                caption=f'يمكنك مشاركة هذا الرابط:\n{link}\n\nسيتم استبدال "اسمك" بالاسم الذي يدخله المستخدم'
            )

    async def handle_batch_names(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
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
                font = ImageFont.truetype(
                    "Playpen_Sans_Arabic/PlaypenSansArabic-VariableFont_wght.ttf",
                    data['font_size'],
                    layout_engine=ImageFont.LAYOUT_RAQM
                )
            except:
                font = ImageFont.load_default()

            text = name.strip()
            reshaped_text = reshape(text)
            bidi_text = get_display(reshaped_text)
            draw.text((data['x_position'], data['y_position']), bidi_text, font=font, fill=data['text_color'])

            img_io = BytesIO()
            img.save(img_io, 'PNG')
            img_io.seek(0)

            pdf.drawImage(img_io, 0, 0, width=img.width, height=img.height)
            if i < len(names) - 1:
                pdf.showPage()

        pdf.save()
        pdf_io.seek(0)

        await update.message.reply_document(document=pdf_io, filename='شهادات.pdf')
        del user_data[user_id]

    async def main() -> None:
        # بناء التطبيق مع تعطيل job_queue
        application = Application.builder() \
            .token(TOKEN) \
            .job_queue(None) \
            .build()

        # إضافة handlers
        application.add_handler(CommandHandler("start", start))
        application.add_handler(MessageHandler(filters.PHOTO, handle_image))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
        application.add_handler(CallbackQueryHandler(button_handler))

        # بدء Flask في خيط منفصل
        from threading import Thread
        Thread(target=app.run, kwargs={'host': '0.0.0.0', 'port': PORT}).start()

        # بدء البوت
        await application.run_polling()

    if __name__ == '__main__':
        asyncio.run(main())