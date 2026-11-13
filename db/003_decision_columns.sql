ALTER TABLE messages ADD COLUMN edited_body TEXT ,
ADD COLUMN decision TEXT CHECK (decision IN ('approve' , 'edit' , 'reject'))