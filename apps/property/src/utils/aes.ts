import CryptoJS from 'crypto-js'

/** AES/ECB/PKCS7，与后端 core/captcha.py 的 aj-captcha 协议互通。 */
export const aesEncrypt = (word: string, keyWord: string): string => {
  const key = CryptoJS.enc.Utf8.parse(keyWord)
  const src = CryptoJS.enc.Utf8.parse(word)
  return CryptoJS.AES.encrypt(src, key, {
    mode: CryptoJS.mode.ECB,
    padding: CryptoJS.pad.Pkcs7,
  }).toString()
}
