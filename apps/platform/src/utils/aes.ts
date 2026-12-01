import CryptoJS from 'crypto-js'

/**
 * AES/ECB/PKCS7 加密，与后端 core/captcha.py 及 aj-captcha 前端协议互通。
 * keyWord 由后端 /captcha/get 下发的 secretKey 提供。
 */
export const aesEncrypt = (word: string, keyWord: string): string => {
  const key = CryptoJS.enc.Utf8.parse(keyWord)
  const srcs = CryptoJS.enc.Utf8.parse(word)
  const encrypted = CryptoJS.AES.encrypt(srcs, key, {
    mode: CryptoJS.mode.ECB,
    padding: CryptoJS.pad.Pkcs7,
  })
  return encrypted.toString()
}
