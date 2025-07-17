import httpx
import logging
import pickle
import numpy as np
import cv2
import os

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def formatSize(bytes):
    try:
        bytes = float(bytes)
        kb = float(bytes / 1024)
        return"%.2f" % (kb)
    except:
        logging.info("传入的字节格式不对")
        return 0

def getimageSize(path):
    try:
        size = os.path.getsize(path)
        return formatSize(size)
    except Exception as err:
        logging.info(err)

def array_2_bytes(im):
    """numpy array转bytes

    Args:
        im (np.array): 图片

    Returns:
        bytes: 图片
    """
    _, buffer = cv2.imencode('.png', im)
    image_bytes = buffer.tobytes()
    return image_bytes


def bytes_2_array(im):
    """bytes转numpy array

    Args:
        im (bytes): 图片

    Returns:
        np.array: 图片
    """
    decoded_im = cv2.imdecode(np.frombuffer(im, np.uint8), cv2.IMREAD_UNCHANGED)
    return decoded_im

class FfsClient(object):
    def __init__(self, host, port, database, table, username, password):
        self.database = database
        self.table = table
        self.client = httpx.Client(
            base_url=f"http://{host}/ffs",
            headers={"Cookie": f"username={username};password={password}"},
            transport=httpx.HTTPTransport(retries=5),
        )
    def read(self,key):
        """从ffs中根据key读取数据

        Args:
            key (string): ffs

        Raises:
            ValueError: _description_

        Returns:
            _type_: _description_
        """
        try:
            res: httpx.Response = self.client.get(
                "", params={"database": self.database, "table": self.table, "key": key},
            )
            if res.headers['response_infos'].endswith("bdb_read_not_exist"):
 
                raise ValueError(f"Vector of key {key} not found.")
        except Exception as e:

            return {}
        return res.content

    def write_img(self,key,value):
        """_summary_

        Args:
            key (_type_): _description_
            value (_type_): _description_
        """
        data = {
            "database": self.database,
            "table": self.table,
            "key": key,
            "last_segment_flag": "yes",
        }
        try:
            res=self.client.post("", data=data, timeout=30,files={"file": value})

            if res.status_code!=200:
                if not ("OK" in res.headers.raw[4][1].decode('utf-8')):
                    # print(f"Key:{key} data write error,post failed-"+str(res.status_code))
     
                    res=self.client.post("", data=data, timeout=30,files={"file": value})
                    if res.status_code!=200:
                        logging.info(f"Key:{key} data retry error,post failed-"+str(res.status_code))
                    else:
                        logging.info(f"Key:{key} data retry write success")
                else:
                    logging.info(f"Key:{key} data write success")
            else:
                logging.info(f"Key:{key} data write success")
        except Exception as e:
            logging.info(e)
            logging.info(f"Key:{key} data write error,msg:"+str(e))

    def write_prompt(self,key,value):
        """_summary_

        Args:
            key (_type_): _description_
            value (_type_): _description_
        """
        data = {
            "database": self.database,
            "table": self.table,
            "key": key,
            "last_segment_flag": "yes",
        }
        try:
            res=self.client.post("", data=data, timeout=30,files={"file": pickle.dumps(value)})
            if res.status_code!=200:
                # print(f"Key:{key} data write error,post failed-"+str(res.status_code))
                logging.info(f"Key:{key} data write error,post failed-"+str(res.status_code))
                res=self.client.post("", data=data, timeout=30,files={"file": pickle.dumps(value)})
                if res.status_code!=200:
                    logging.info(f"Key:{key} data retry error,post failed-"+str(res.status_code))
                else:
                    logging.info(f"Key:{key} data retry write success")
            else:
                logging.info(f"Key:{key} data write success")
        except Exception as e:
            logging.info(e)
            logging.info(f"Key:{key} data write error,msg:"+str(e))
        
    def write_base64(self,key,value):
        data = {
            "database": self.database,
            "table": self.table,
            "key": key,
            "last_segment_flag": "yes",
        }
        
        try:
            res=self.client.post("", data=data, timeout=30,files={"file": value})
            if res.status_code!=200:
                # print(f"Key:{key} data write error,post failed-"+str(res.status_code))
                logging.info(f"Key:{key} data write error,post failed-"+str(res.status_code))
                res=self.client.post("", data=data, timeout=30,files={"file": value})
                if res.status_code!=200:
                    logging.info(f"Key:{key} data retry error,post failed-"+str(res.status_code))
                else:
                    logging.info(f"Key:{key} data retry write success")
            else:
                logging.info(f"Key:{key} data write success")
        except Exception as e:
            logging.info(e)
            logging.info(f"Key:{key} data write error,msg:"+str(e))

    def update(self,key,value):
        """_summary_

        Args:
            key (_type_): _description_
            value (_type_): _description_
        """
        data = {
            "database": self.database,
            "table": self.table,
            "key": key,
            "last_segment_flag": "yes",
        }

        self.client.put("", data=data, files={"file": pickle.dumps(value)})

    def close(self):
        self.client.close()