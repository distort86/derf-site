on run argv
  set jsPath to item 1 of argv
  set siteKey to item 2 of argv
  set jsCode to read jsPath as «class utf8»
  tell application "Safari"
    set targetTab to missing value
    repeat with w in windows
      repeat with t in tabs of w
        set u to URL of t
        if siteKey is "instagram" then
          if u contains "instagram.com" then
            if u contains "instagram.com/accounts/login" or u contains "instagram.com/?next" then
              if targetTab is missing value then set targetTab to t
            else if u contains "instagram.com/p/" then
              set targetTab to t
              exit repeat
            else if u contains "instagram.com/reel/" then
              set targetTab to t
              exit repeat
            else if u contains "instagram.com/reels/" then
              if targetTab is missing value then set targetTab to t
            else if u is not "https://www.instagram.com/" and u does not contain "instagram.com/#" then
              set targetTab to t
            else
              if targetTab is missing value then set targetTab to t
            end if
          end if
        else if siteKey is "tiktok" then
          if u contains "tiktok.com" then
            set targetTab to t
            exit repeat
          end if
        else if siteKey is "vk" then
          if u contains "vk.ru/derfmusic" or u contains "vk.com/derfmusic" then
            set targetTab to t
            exit repeat
          else if u contains "vk.ru/groups/dashboard" or u contains "vk.com/groups/dashboard" then
            if targetTab is missing value then set targetTab to t
          end if
        end if
      end repeat
      if targetTab is not missing value then exit repeat
    end repeat
    if targetTab is missing value then
      if siteKey is "instagram" then
        set startUrl to "https://www.instagram.com/derf.band/"
      else if siteKey is "tiktok" then
        set startUrl to "https://www.tiktok.com/tiktokstudio/upload"
      else
        set startUrl to "https://vk.ru/derfmusic"
      end if
      set targetTab to make new tab at end of tabs of window 1 with properties {URL:startUrl}
      delay 2
    end if
    return do JavaScript jsCode in targetTab
  end tell
end run